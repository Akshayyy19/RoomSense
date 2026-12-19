from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..auth import get_current_user
from ..database import get_db
from ..models import (
    DesignItem,
    DesignVersion,
    FurnitureCatalogItem,
    Project,
    Room,
    RoomOpening,
    ScanJob,
    User,
)
from ..schemas import (
    DesignVersionCreate,
    DesignVersionOut,
    ProjectCreateRequest,
    ProjectDetailOut,
    ProjectSummaryOut,
    ProjectUpdateRequest,
    RoomOut,
    RoomUpdateRequest,
    ScanJobOut,
    VersionComparisonOut,
)
from ..services.validator import validate_and_score_layout


router = APIRouter(prefix="/api/projects", tags=["Projects"])


def get_owned_project(project_id: int, user: User, db: Session) -> Project:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.room).selectinload(Room.openings),
            selectinload(Project.versions).selectinload(DesignVersion.items),
            selectinload(Project.scan_jobs),
        )
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this project.",
        )
    return project


def _catalog_dict(db: Session) -> dict[int, dict]:
    items = db.scalars(select(FurnitureCatalogItem)).all()
    return {
        c.id: {
            "id": c.id,
            "name": c.name,
            "category": c.category,
            "clearance_front": c.clearance_front,
            "clearance_side": c.clearance_side,
            "wall_mounted": c.wall_mounted,
            "shape_type": c.shape_type,
        }
        for c in items
    }


def _room_dict(room: Room) -> dict:
    return {
        "length": room.length,
        "width": room.width,
        "height": room.height,
    }


def _openings_list(room: Room) -> list[dict]:
    return [
        {
            "id": o.id,
            "opening_type": o.opening_type,
            "wall": o.wall,
            "offset_along_wall": o.offset_along_wall,
            "width": o.width,
            "height": o.height,
            "sill_height": o.sill_height,
            "swing_direction": o.swing_direction,
            "clearance_depth": o.clearance_depth,
            "label": o.label,
        }
        for o in room.openings
    ]


def _scan_to_out(job: ScanJob) -> ScanJobOut:
    pc_url = (
        f"/api/projects/{job.project_id}/scan/{job.id}/point-cloud"
        if job.point_cloud_json_path
        else None
    )
    return ScanJobOut(
        id=job.id,
        project_id=job.project_id,
        status=job.status,
        progress_pct=job.progress_pct,
        status_message=job.status_message,
        input_type=job.input_type,
        frames_extracted=job.frames_extracted,
        frames_kept=job.frames_kept,
        estimated_length=job.estimated_length,
        estimated_width=job.estimated_width,
        estimated_height=job.estimated_height,
        detected_openings_json=job.detected_openings_json or [],
        detected_objects_json=job.detected_objects_json or [],
        point_cloud_url=pc_url,
        preview_frames_json=job.preview_frames_json or [],
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("", response_model=list[ProjectSummaryOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(Project)
        .options(selectinload(Project.versions))
        .where(Project.owner_id == current_user.id)
        .order_by(Project.updated_at.desc())
    )
    projects = db.scalars(stmt).all()
    out: list[ProjectSummaryOut] = []
    for p in projects:
        latest_ver = p.versions[0] if p.versions else None
        out.append(
            ProjectSummaryOut(
                id=p.id,
                owner_id=p.owner_id,
                name=p.name,
                description=p.description,
                room_type=p.room_type,
                creation_mode=p.creation_mode,
                active_version_id=p.active_version_id,
                created_at=p.created_at,
                updated_at=p.updated_at,
                latest_score=latest_ver.layout_score if latest_ver else None,
                version_count=len(p.versions),
                warning_count=len(latest_ver.warnings_json) if latest_ver else 0,
            )
        )
    return out


@router.post("", response_model=ProjectDetailOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        room_type=payload.room_type,
        creation_mode=payload.creation_mode,
    )
    db.add(project)
    db.flush()

    room = Room(
        project_id=project.id,
        length=payload.length,
        width=payload.width,
        height=payload.height,
        calibration_status="uncalibrated" if payload.creation_mode == "scan" else "not_required",
    )
    db.add(room)
    db.flush()

    openings_input = payload.openings
    if openings_input is None:
        # Sensible starter door + window for manual kitchens
        openings_to_create = [
            RoomOpening(
                room_id=room.id,
                opening_type="door",
                wall="south",
                offset_along_wall=min(0.45, max(0.1, payload.length - 1.1)),
                width=0.90,
                height=2.10,
                sill_height=0.0,
                swing_direction="inward",
                clearance_depth=0.95,
                label="Entrance Door",
            ),
            RoomOpening(
                room_id=room.id,
                opening_type="window",
                wall="north",
                offset_along_wall=max(0.2, (payload.length - 1.2) / 2.0),
                width=min(1.20, payload.length * 0.5),
                height=1.15,
                sill_height=0.95,
                swing_direction="sliding",
                clearance_depth=0.45,
                label="Kitchen Window",
            ),
        ]
    else:
        openings_to_create = [
            RoomOpening(room_id=room.id, **o.model_dump(exclude={"id"}))
            for o in openings_input
        ]
    db.add_all(openings_to_create)
    db.flush()
    db.refresh(room)

    # Create initial version v1
    initial_items: list[DesignItem] = []
    if payload.creation_mode == "manual" and payload.seed_starter_kitchen:
        catalog = {
            c.shape_type: c
            for c in db.scalars(select(FurnitureCatalogItem)).all()
        }
        half_w = payload.width / 2.0
        half_l = payload.length / 2.0
        if "sink" in catalog:
            c = catalog["sink"]
            initial_items.append(
                DesignItem(
                    catalog_item_id=c.id,
                    label="Kitchen Sink",
                    x=0.0,
                    y=0.0,
                    z=round(-half_w + c.default_depth / 2.0 + 0.03, 2),
                    rotation_y=0.0,
                    width=c.default_width,
                    depth=c.default_depth,
                    height=c.default_height,
                    is_fixed=False,
                    color_hex=c.color_hex,
                )
            )
        if "fridge" in catalog:
            c = catalog["fridge"]
            initial_items.append(
                DesignItem(
                    catalog_item_id=c.id,
                    label="Refrigerator",
                    x=round(-half_l + c.default_width / 2.0 + 0.08, 2),
                    y=0.0,
                    z=round(-half_w + c.default_depth / 2.0 + 0.03, 2),
                    rotation_y=0.0,
                    width=c.default_width,
                    depth=c.default_depth,
                    height=c.default_height,
                    is_fixed=False,
                    color_hex=c.color_hex,
                )
            )
        if "stove" in catalog:
            c = catalog["stove"]
            initial_items.append(
                DesignItem(
                    catalog_item_id=c.id,
                    label="Cooking Stove",
                    x=round(half_l - c.default_width / 2.0 - 0.10, 2),
                    y=0.0,
                    z=round(-half_w + c.default_depth / 2.0 + 0.03, 2),
                    rotation_y=0.0,
                    width=c.default_width,
                    depth=c.default_depth,
                    height=c.default_height,
                    is_fixed=False,
                    color_hex=c.color_hex,
                )
            )

    cat_map = _catalog_dict(db)
    items_payload = [
        {
            "catalog_item_id": it.catalog_item_id,
            "label": it.label,
            "x": it.x,
            "y": it.y,
            "z": it.z,
            "rotation_y": it.rotation_y,
            "width": it.width,
            "depth": it.depth,
            "height": it.height,
            "is_fixed": it.is_fixed,
        }
        for it in initial_items
    ]
    eval_res = validate_and_score_layout(
        _room_dict(room), _openings_list(room), items_payload, cat_map
    )

    version = DesignVersion(
        project_id=project.id,
        version_number=1,
        name="Initial Layout" if payload.creation_mode == "manual" else "Empty Room Workspace",
        notes="Created on project initialization.",
        source="manual",
        layout_score=eval_res["layout_score"],
        score_breakdown_json=eval_res["score_breakdown"],
        warnings_json=eval_res["warnings"],
        explanation="Baseline design version.",
        room_snapshot_json=_room_dict(room),
    )
    version.items = initial_items
    db.add(version)
    db.flush()
    project.active_version_id = version.id
    db.commit()

    return get_project_detail(project.id, db, current_user)


@router.get("/{project_id}", response_model=ProjectDetailOut)
def get_project_detail(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    latest_scan = _scan_to_out(project.scan_jobs[0]) if project.scan_jobs else None
    return ProjectDetailOut(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        room_type=project.room_type,
        creation_mode=project.creation_mode,
        active_version_id=project.active_version_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        room=RoomOut.model_validate(project.room),
        versions=[DesignVersionOut.model_validate(v) for v in project.versions],
        latest_scan_job=latest_scan,
    )


@router.patch("/{project_id}", response_model=ProjectSummaryOut)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description.strip()
    if payload.active_version_id is not None:
        ver_ids = {v.id for v in project.versions}
        if payload.active_version_id not in ver_ids:
            raise HTTPException(status_code=400, detail="Version does not belong to this project.")
        project.active_version_id = payload.active_version_id
    db.commit()
    db.refresh(project)
    latest_ver = project.versions[0] if project.versions else None
    return ProjectSummaryOut(
        id=project.id,
        owner_id=project.owner_id,
        name=project.name,
        description=project.description,
        room_type=project.room_type,
        creation_mode=project.creation_mode,
        active_version_id=project.active_version_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
        latest_score=latest_ver.layout_score if latest_ver else None,
        version_count=len(project.versions),
        warning_count=len(latest_ver.warnings_json) if latest_ver else 0,
    )


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    db.delete(project)
    db.commit()
    return None


@router.put("/{project_id}/room", response_model=RoomOut)
def update_room(
    project_id: int,
    payload: RoomUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    room = project.room
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")

    room.length = payload.length
    room.width = payload.width
    room.height = payload.height
    room.wall_thickness = payload.wall_thickness
    room.floor_material = payload.floor_material
    room.wall_color = payload.wall_color

    if payload.openings is not None:
        for existing in list(room.openings):
            db.delete(existing)
        db.flush()
        for o in payload.openings:
            wall_len = payload.length if o.wall in {"north", "south"} else payload.width
            clamped_offset = max(0.0, min(o.offset_along_wall, max(0.0, wall_len - o.width)))
            db.add(
                RoomOpening(
                    room_id=room.id,
                    opening_type=o.opening_type,
                    wall=o.wall,
                    offset_along_wall=round(clamped_offset, 2),
                    width=min(o.width, wall_len),
                    height=min(o.height, payload.height),
                    sill_height=o.sill_height,
                    swing_direction=o.swing_direction,
                    clearance_depth=o.clearance_depth,
                    label=o.label,
                )
            )

    db.commit()
    db.refresh(room)
    return room


@router.post("/{project_id}/versions", response_model=DesignVersionOut, status_code=status.HTTP_201_CREATED)
def save_design_version(
    project_id: int,
    payload: DesignVersionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    room = project.room
    cat_map = _catalog_dict(db)

    items_dicts = [it.model_dump() for it in payload.items]
    eval_res = validate_and_score_layout(
        _room_dict(room), _openings_list(room), items_dicts, cat_map
    )

    next_num = max((v.version_number for v in project.versions), default=0) + 1
    version = DesignVersion(
        project_id=project.id,
        version_number=next_num,
        name=payload.name.strip(),
        notes=payload.notes.strip(),
        source=payload.source,
        layout_score=eval_res["layout_score"],
        score_breakdown_json=eval_res["score_breakdown"],
        warnings_json=eval_res["warnings"],
        explanation=payload.explanation,
        room_snapshot_json=_room_dict(room),
    )
    version.items = [
        DesignItem(
            catalog_item_id=it.catalog_item_id,
            label=it.label,
            x=it.x,
            y=it.y,
            z=it.z,
            rotation_y=it.rotation_y,
            width=it.width,
            depth=it.depth,
            height=it.height,
            is_fixed=it.is_fixed,
            color_hex=it.color_hex,
        )
        for it in payload.items
    ]
    db.add(version)
    db.flush()
    project.active_version_id = version.id
    db.commit()
    db.refresh(version)
    return version


@router.get("/{project_id}/versions/compare", response_model=VersionComparisonOut)
def compare_versions(
    project_id: int,
    version_a_id: int = Query(...),
    version_b_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    by_id = {v.id: v for v in project.versions}
    va = by_id.get(version_a_id)
    vb = by_id.get(version_b_id)
    if not va or not vb:
        raise HTTPException(status_code=404, detail="One or both versions not found in this project.")

    score_delta = round(vb.layout_score - va.layout_score, 1)
    warn_delta = len(vb.warnings_json) - len(va.warnings_json)
    item_delta = len(vb.items) - len(va.items)

    summary = [
        f"Score changed from {va.layout_score} to {vb.layout_score} ({'+' if score_delta >= 0 else ''}{score_delta}).",
        f"Warnings changed from {len(va.warnings_json)} to {len(vb.warnings_json)} ({'+' if warn_delta >= 0 else ''}{warn_delta}).",
        f"Furniture count changed from {len(va.items)} to {len(vb.items)}.",
    ]
    return VersionComparisonOut(
        version_a=DesignVersionOut.model_validate(va),
        version_b=DesignVersionOut.model_validate(vb),
        score_delta=score_delta,
        warning_count_delta=warn_delta,
        item_count_delta=item_delta,
        summary=summary,
    )
