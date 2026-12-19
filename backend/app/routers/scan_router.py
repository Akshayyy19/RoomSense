import json
from pathlib import Path
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..database import get_db
from ..models import (
    DesignItem,
    DesignVersion,
    FurnitureCatalogItem,
    RoomOpening,
    ScanJob,
    ScanMediaFile,
    User,
)
from ..schemas import (
    CalibrationRequest,
    CalibrationResponse,
    DesignVersionOut,
    RoomOut,
    ScanJobOut,
)
from ..services.scanner import (
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    run_scan_pipeline_job,
    scale_point_cloud_file,
)
from ..services.validator import validate_and_score_layout
from .projects_router import (
    _catalog_dict,
    _openings_list,
    _room_dict,
    _scan_to_out,
    get_owned_project,
)


router = APIRouter(prefix="/api/projects/{project_id}/scan", tags=["Room Scanning & Calibration"])


def _get_user_header_or_query(
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_token = token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    if raw_token:
        try:
            payload = jwt.decode(
                raw_token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
            )
            uid = int(payload.get("sub", "0"))
            user = db.get(User, uid)
            if user and user.is_active:
                return user
        except (jwt.PyJWTError, ValueError):
            pass
    raise HTTPException(status_code=401, detail="Authentication token required.")


@router.post("/upload", response_model=ScanJobOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_scan_media(
    project_id: int,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one photo or video.")

    has_video = False
    validated_files: list[tuple[UploadFile, str, str]] = []
    for f in files:
        ext = Path(f.filename or "upload.jpg").suffix.lower()
        if ext in VIDEO_EXTENSIONS:
            has_video = True
            validated_files.append((f, "video", ext))
        elif ext in IMAGE_EXTENSIONS:
            validated_files.append((f, "image", ext))
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported media file '{f.filename}'. Upload JPG/PNG/WebP images or MP4/MOV/WebM video.",
            )

    job = ScanJob(
        project_id=project.id,
        status="queued",
        progress_pct=5,
        status_message="Media uploaded; queued for OpenCV frame extraction...",
        input_type="video" if has_video else "images",
    )
    db.add(job)
    db.flush()

    raw_dir = settings.storage_dir / "projects" / str(project.id) / "scans" / str(job.id) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    for idx, (upload, ftype, ext) in enumerate(validated_files):
        safe_name = f"media_{idx:03d}{ext}"
        dest = raw_dir / safe_name
        content = await upload.read()
        dest.write_bytes(content)
        db.add(
            ScanMediaFile(
                scan_job_id=job.id,
                file_type=ftype,
                original_filename=upload.filename or safe_name,
                storage_path=str(dest),
                file_size_bytes=len(content),
            )
        )

    project.creation_mode = "scan"
    db.commit()
    db.refresh(job)

    background_tasks.add_task(run_scan_pipeline_job, job.id)
    return _scan_to_out(job)


@router.get("/{job_id}", response_model=ScanJobOut)
def get_scan_job_status(
    project_id: int,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    job = db.get(ScanJob, job_id)
    if not job or job.project_id != project.id:
        raise HTTPException(status_code=404, detail="Scan job not found.")
    return _scan_to_out(job)


@router.get("/{job_id}/frames/{filename}")
def get_scan_frame(
    project_id: int,
    job_id: int,
    filename: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_get_user_header_or_query),
):
    project = get_owned_project(project_id, current_user, db)
    job = db.get(ScanJob, job_id)
    if not job or job.project_id != project.id:
        raise HTTPException(status_code=404, detail="Scan job not found.")

    safe_filename = Path(filename).name
    frame_path = (
        settings.storage_dir
        / "projects"
        / str(project.id)
        / "scans"
        / str(job.id)
        / "frames"
        / safe_filename
    )
    if not frame_path.exists():
        raise HTTPException(status_code=404, detail="Frame not found.")
    return FileResponse(frame_path)


@router.get("/{job_id}/point-cloud")
def get_scan_point_cloud(
    project_id: int,
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    job = db.get(ScanJob, job_id)
    if not job or job.project_id != project.id or not job.point_cloud_json_path:
        raise HTTPException(status_code=404, detail="Point cloud not available.")
    pc_path = Path(job.point_cloud_json_path)
    if not pc_path.exists():
        raise HTTPException(status_code=404, detail="Point cloud file missing.")
    return json.loads(pc_path.read_text(encoding="utf-8"))


@router.post("/{job_id}/calibrate", response_model=CalibrationResponse)
def calibrate_and_apply_scan(
    project_id: int,
    job_id: int,
    payload: CalibrationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(project_id, current_user, db)
    job = db.get(ScanJob, job_id)
    if not job or job.project_id != project.id:
        raise HTTPException(status_code=404, detail="Scan job not found.")

    raw_wall_len = (
        job.estimated_length
        if payload.reference_wall in {"north", "south"}
        else job.estimated_width
    )
    if raw_wall_len <= 0.05:
        raise HTTPException(status_code=400, detail="Invalid uncalibrated wall dimension.")

    scale_factor = payload.known_length_meters / raw_wall_len
    new_length = round(max(1.8, min(20.0, job.estimated_length * scale_factor)), 2)
    new_width = round(max(1.8, min(20.0, job.estimated_width * scale_factor)), 2)
    new_height = round(
        payload.actual_height_meters
        if payload.actual_height_meters
        else max(2.2, min(4.5, job.estimated_height * scale_factor)),
        2,
    )

    room = project.room
    room.length = new_length
    room.width = new_width
    room.height = new_height
    room.has_visual_reconstruction = True
    room.calibration_status = "calibrated"
    room.calibration_scale_factor = round(scale_factor, 4)
    room.calibration_reference_wall = payload.reference_wall
    room.calibration_known_length = payload.known_length_meters

    # Scale point cloud file so visual mesh aligns with calibrated editable room
    if job.point_cloud_json_path:
        scale_point_cloud_file(
            job.point_cloud_json_path, scale_factor, new_length, new_width, new_height
        )
        room.point_cloud_path = job.point_cloud_json_path

    # Update openings (user-corrected or scaled detected openings)
    for existing in list(room.openings):
        db.delete(existing)
    db.flush()

    if payload.corrected_openings is not None:
        for o in payload.corrected_openings:
            wall_len = new_length if o.wall in {"north", "south"} else new_width
            db.add(
                RoomOpening(
                    room_id=room.id,
                    opening_type=o.opening_type,
                    wall=o.wall,
                    offset_along_wall=round(min(o.offset_along_wall, max(0.0, wall_len - o.width)), 2),
                    width=min(o.width, wall_len),
                    height=min(o.height, new_height),
                    sill_height=o.sill_height,
                    swing_direction=o.swing_direction,
                    clearance_depth=o.clearance_depth,
                    label=o.label,
                )
            )
    else:
        for det in job.detected_openings_json or []:
            wall = det.get("wall", "north")
            wall_len = new_length if wall in {"north", "south"} else new_width
            w_scaled = round(min(wall_len, float(det.get("width", 0.9)) * scale_factor), 2)
            off_scaled = round(
                min(max(0.0, wall_len - w_scaled), float(det.get("offset_along_wall", 0.4)) * scale_factor),
                2,
            )
            db.add(
                RoomOpening(
                    room_id=room.id,
                    opening_type=det.get("opening_type", "door"),
                    wall=wall,
                    offset_along_wall=off_scaled,
                    width=w_scaled,
                    height=min(new_height, float(det.get("height", 2.1))),
                    sill_height=float(det.get("sill_height", 0.0)),
                    swing_direction=det.get("swing_direction", "inward"),
                    clearance_depth=float(det.get("clearance_depth", 0.95)),
                    label=det.get("label", "Scanned Opening"),
                )
            )

    db.flush()
    db.refresh(room)

    # Optionally convert detected objects into a calibrated editable DesignVersion
    created_version: DesignVersion | None = None
    if payload.apply_detected_objects:
        catalog_items = db.scalars(select(FurnitureCatalogItem)).all()
        by_name = {c.name: c for c in catalog_items}
        fallback_cat = catalog_items[0] if catalog_items else None

        design_items: list[DesignItem] = []
        for obj in job.detected_objects_json or []:
            cat = by_name.get(obj.get("catalog_name", ""), fallback_cat)
            if not cat:
                continue
            design_items.append(
                DesignItem(
                    catalog_item_id=cat.id,
                    label=obj.get("label", cat.name),
                    x=round(float(obj.get("x", 0.0)) * scale_factor, 2),
                    y=float(obj.get("y", 0.0)),
                    z=round(float(obj.get("z", 0.0)) * scale_factor, 2),
                    rotation_y=float(obj.get("rotation_y", 0.0)),
                    width=cat.default_width,
                    depth=cat.default_depth,
                    height=cat.default_height,
                    is_fixed=False,
                    color_hex=cat.color_hex,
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
            for it in design_items
        ]
        eval_res = validate_and_score_layout(
            _room_dict(room), _openings_list(room), items_payload, cat_map
        )
        next_ver_num = max((v.version_number for v in project.versions), default=0) + 1
        created_version = DesignVersion(
            project_id=project.id,
            version_number=next_ver_num,
            name=f"Calibrated Scan (Scale {scale_factor:.2f}x)",
            notes=f"Calibrated against {payload.reference_wall} wall = {payload.known_length_meters:.2f}m.",
            source="scan_import",
            layout_score=eval_res["layout_score"],
            score_breakdown_json=eval_res["score_breakdown"],
            warnings_json=eval_res["warnings"],
            explanation="Converted from 3D scan reconstruction after user measurement calibration.",
            room_snapshot_json=_room_dict(room),
        )
        created_version.items = design_items
        db.add(created_version)
        db.flush()
        project.active_version_id = created_version.id

    job.status = "completed"
    job.status_message = f"Calibrated with scale factor {scale_factor:.3f}x and converted to editable 3D room."

    # Optional independent wall accuracy check: Error (%) = |Estimated - Actual| / Actual * 100
    validation_error_pct: float | None = None
    if payload.check_wall_actual_meters:
        other_estimated = (
            new_width if payload.reference_wall in {"north", "south"} else new_length
        )
        validation_error_pct = round(
            abs(other_estimated - payload.check_wall_actual_meters)
            / payload.check_wall_actual_meters
            * 100.0,
            2,
        )

    db.commit()
    db.refresh(room)
    if created_version:
        db.refresh(created_version)

    return CalibrationResponse(
        room=RoomOut.model_validate(room),
        scale_factor=round(scale_factor, 4),
        calibrated_length=new_length,
        calibrated_width=new_width,
        calibrated_height=new_height,
        validation_error_pct=validation_error_pct,
        created_version=DesignVersionOut.model_validate(created_version)
        if created_version
        else None,
    )
