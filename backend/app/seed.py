from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .models import (
    DesignItem,
    DesignVersion,
    FurnitureCatalogItem,
    Project,
    Room,
    RoomOpening,
    User,
)


DEFAULT_CATALOG = [
    {
        "name": "Refrigerator",
        "category": "appliance",
        "default_width": 0.80,
        "default_depth": 0.72,
        "default_height": 1.85,
        "min_width": 0.60,
        "max_width": 1.20,
        "min_depth": 0.60,
        "max_depth": 0.90,
        "min_height": 1.50,
        "max_height": 2.15,
        "clearance_front": 0.90,
        "clearance_side": 0.05,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#94a3b8",
        "shape_type": "fridge",
        "description": "Double-door tall refrigerator requiring front door-swing clearance.",
    },
    {
        "name": "Cooking Stove / Range",
        "category": "appliance",
        "default_width": 0.76,
        "default_depth": 0.65,
        "default_height": 0.90,
        "min_width": 0.60,
        "max_width": 1.10,
        "min_depth": 0.55,
        "max_depth": 0.80,
        "min_height": 0.82,
        "max_height": 0.96,
        "clearance_front": 0.95,
        "clearance_side": 0.05,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#334155",
        "shape_type": "stove",
        "description": "4-burner range with oven and safe standing clearance in front.",
    },
    {
        "name": "Kitchen Sink Unit",
        "category": "fixture",
        "default_width": 0.90,
        "default_depth": 0.62,
        "default_height": 0.88,
        "min_width": 0.60,
        "max_width": 1.40,
        "min_depth": 0.50,
        "max_depth": 0.75,
        "min_height": 0.82,
        "max_height": 0.95,
        "clearance_front": 0.85,
        "clearance_side": 0.02,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#cbd5e1",
        "shape_type": "sink",
        "description": "Countertop sink cabinet with basin and faucet fixture.",
    },
    {
        "name": "Base Cabinet",
        "category": "cabinet",
        "default_width": 0.80,
        "default_depth": 0.60,
        "default_height": 0.88,
        "min_width": 0.40,
        "max_width": 1.80,
        "min_depth": 0.45,
        "max_depth": 0.75,
        "min_height": 0.75,
        "max_height": 0.96,
        "clearance_front": 0.75,
        "clearance_side": 0.0,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#d97706",
        "shape_type": "cabinet",
        "description": "Modular lower kitchen counter and storage cabinet.",
    },
    {
        "name": "Wall Shelf / Upper Cabinet",
        "category": "cabinet",
        "default_width": 0.90,
        "default_depth": 0.35,
        "default_height": 0.70,
        "min_width": 0.40,
        "max_width": 1.80,
        "min_depth": 0.25,
        "max_depth": 0.45,
        "min_height": 0.40,
        "max_height": 1.00,
        "clearance_front": 0.45,
        "clearance_side": 0.0,
        "wall_mounted": True,
        "mount_height": 1.45,
        "color_hex": "#b45309",
        "shape_type": "wall_cabinet",
        "description": "Elevated wall-mounted storage cabinet or open shelf.",
    },
    {
        "name": "Kitchen Island / Prep Counter",
        "category": "cabinet",
        "default_width": 1.40,
        "default_depth": 0.80,
        "default_height": 0.90,
        "min_width": 0.90,
        "max_width": 2.40,
        "min_depth": 0.60,
        "max_depth": 1.20,
        "min_height": 0.85,
        "max_height": 0.98,
        "clearance_front": 0.90,
        "clearance_side": 0.75,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#0f766e",
        "shape_type": "island",
        "description": "Freestanding center prep island requiring circulation clearance.",
    },
    {
        "name": "Pantry / Storage Rack",
        "category": "storage",
        "default_width": 0.75,
        "default_depth": 0.48,
        "default_height": 1.80,
        "min_width": 0.45,
        "max_width": 1.30,
        "min_depth": 0.35,
        "max_depth": 0.65,
        "min_height": 1.10,
        "max_height": 2.20,
        "clearance_front": 0.75,
        "clearance_side": 0.04,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#78716c",
        "shape_type": "rack",
        "description": "Tall multi-tier kitchen pantry rack for dry goods and utensils.",
    },
    {
        "name": "Dining Table",
        "category": "dining",
        "default_width": 1.30,
        "default_depth": 0.80,
        "default_height": 0.76,
        "min_width": 0.75,
        "max_width": 2.20,
        "min_depth": 0.65,
        "max_depth": 1.20,
        "min_height": 0.70,
        "max_height": 0.82,
        "clearance_front": 0.75,
        "clearance_side": 0.60,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#92400e",
        "shape_type": "table",
        "description": "Compact breakfast or dining table.",
    },
    {
        "name": "Dining Chair",
        "category": "dining",
        "default_width": 0.46,
        "default_depth": 0.48,
        "default_height": 0.85,
        "min_width": 0.38,
        "max_width": 0.60,
        "min_depth": 0.40,
        "max_depth": 0.60,
        "min_height": 0.75,
        "max_height": 1.00,
        "clearance_front": 0.45,
        "clearance_side": 0.05,
        "wall_mounted": False,
        "mount_height": 0.0,
        "color_hex": "#475569",
        "shape_type": "chair",
        "description": "Standard kitchen or dining chair.",
    },
]


def seed_database(db: Session) -> None:
    # Seed furniture catalog if empty
    existing_catalog = db.scalars(select(FurnitureCatalogItem)).all()
    catalog_by_name = {item.name: item for item in existing_catalog}

    for entry in DEFAULT_CATALOG:
        if entry["name"] not in catalog_by_name:
            item = FurnitureCatalogItem(**entry)
            db.add(item)
            db.flush()
            catalog_by_name[item.name] = item

    # Seed default homeowner & admin accounts if no users exist
    user_count = len(db.scalars(select(User)).all())
    if user_count == 0:
        homeowner = User(
            name="Demo Homeowner",
            email="homeowner@roomsense.dev",
            password_hash=hash_password("roomsense123"),
            role="homeowner",
        )
        admin = User(
            name="RoomSense Admin",
            email="admin@roomsense.dev",
            password_hash=hash_password("admin1234"),
            role="admin",
        )
        db.add_all([homeowner, admin])
        db.flush()

        # Seed a realistic starter kitchen project for the demo homeowner
        project = Project(
            owner_id=homeowner.id,
            name="Sample Modern Kitchen",
            description="4.6m x 3.6m rectangular kitchen ready for validation and AI layout optimization.",
            room_type="kitchen",
            creation_mode="manual",
        )
        db.add(project)
        db.flush()

        room = Room(
            project_id=project.id,
            length=4.6,
            width=3.6,
            height=2.8,
            wall_thickness=0.15,
            floor_material="light_oak",
            wall_color="#f1f5f9",
            calibration_status="not_required",
        )
        db.add(room)
        db.flush()

        openings = [
            RoomOpening(
                room_id=room.id,
                opening_type="door",
                wall="south",
                offset_along_wall=0.45,
                width=0.90,
                height=2.10,
                sill_height=0.0,
                swing_direction="inward",
                clearance_depth=0.95,
                label="Main Kitchen Door",
            ),
            RoomOpening(
                room_id=room.id,
                opening_type="window",
                wall="north",
                offset_along_wall=1.55,
                width=1.40,
                height=1.20,
                sill_height=0.95,
                swing_direction="sliding",
                clearance_depth=0.50,
                label="North Garden Window",
            ),
        ]
        db.add_all(openings)
        db.flush()

        fridge = catalog_by_name["Refrigerator"]
        sink = catalog_by_name["Kitchen Sink Unit"]
        stove = catalog_by_name["Cooking Stove / Range"]
        cabinet = catalog_by_name["Base Cabinet"]
        table = catalog_by_name["Dining Table"]
        chair = catalog_by_name["Dining Chair"]

        # Coordinate system: room centered at (0, 0), X in [-L/2, +L/2], Z in [-W/2, +W/2]
        # North wall is Z = -W/2 = -1.8, South wall is Z = +W/2 = +1.8
        # West wall is X = -L/2 = -2.3, East wall is X = +L/2 = +2.3
        starter_items = [
            DesignItem(
                catalog_item_id=sink.id,
                label="Kitchen Sink",
                x=-0.10,
                y=0.0,
                z=-1.46,
                rotation_y=0.0,
                width=sink.default_width,
                depth=sink.default_depth,
                height=sink.default_height,
                is_fixed=True,
                color_hex=sink.color_hex,
            ),
            DesignItem(
                catalog_item_id=cabinet.id,
                label="Prep Base Cabinet",
                x=0.80,
                y=0.0,
                z=-1.47,
                rotation_y=0.0,
                width=cabinet.default_width,
                depth=cabinet.default_depth,
                height=cabinet.default_height,
                is_fixed=False,
                color_hex=cabinet.color_hex,
            ),
            DesignItem(
                catalog_item_id=stove.id,
                label="Gas Stove",
                x=1.65,
                y=0.0,
                z=-1.45,
                rotation_y=0.0,
                width=stove.default_width,
                depth=stove.default_depth,
                height=stove.default_height,
                is_fixed=False,
                color_hex=stove.color_hex,
            ),
            DesignItem(
                catalog_item_id=fridge.id,
                label="Refrigerator",
                x=-1.82,
                y=0.0,
                z=-1.35,
                rotation_y=0.0,
                width=fridge.default_width,
                depth=fridge.default_depth,
                height=fridge.default_height,
                is_fixed=False,
                color_hex=fridge.color_hex,
            ),
            DesignItem(
                catalog_item_id=table.id,
                label="Breakfast Table",
                x=0.75,
                y=0.0,
                z=0.75,
                rotation_y=0.0,
                width=table.default_width,
                depth=table.default_depth,
                height=table.default_height,
                is_fixed=False,
                color_hex=table.color_hex,
            ),
            DesignItem(
                catalog_item_id=chair.id,
                label="Chair 1",
                x=0.75,
                y=0.0,
                z=1.35,
                rotation_y=3.14159,
                width=chair.default_width,
                depth=chair.default_depth,
                height=chair.default_height,
                is_fixed=False,
                color_hex=chair.color_hex,
            ),
        ]

        version = DesignVersion(
            project_id=project.id,
            version_number=1,
            name="Initial Kitchen Layout",
            notes="Starter manual kitchen layout with sink pinned under the north window.",
            source="manual",
            layout_score=91.5,
            score_breakdown_json={
                "total_score": 91.5,
                "collision_score": 100.0,
                "opening_access_score": 100.0,
                "clearance_score": 88.0,
                "ergonomics_score": 85.0,
                "space_efficiency_score": 84.0,
            },
            warnings_json=[],
            explanation="Initial layout seeded for demonstration.",
            room_snapshot_json={"length": 4.6, "width": 3.6, "height": 2.8},
        )
        version.items = starter_items
        db.add(version)
        db.flush()
        project.active_version_id = version.id

    db.commit()
