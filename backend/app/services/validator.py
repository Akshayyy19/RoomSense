import math
from typing import Any
import numpy as np

from .geometry import (
    dist_2d,
    get_front_clearance_box,
    get_obb_aabb_2d,
    get_opening_clearance_rect,
    min_wall_distance,
    obbs_overlap_2d,
    rect_to_obb,
    vertical_overlap,
)


def _item_key(item: dict[str, Any], idx: int) -> int | str:
    return item.get("id") if item.get("id") is not None else f"idx-{idx}"


def _compute_walkway_metrics(
    room_length: float,
    room_width: float,
    items: list[dict[str, Any]],
    openings: list[dict[str, Any]],
) -> tuple[float, float]:
    """
    Build a coarse 0.15m occupancy grid at walking height (0.05m..1.90m)
    to evaluate navigable walking clearance & free floor ratio.
    Returns (min_aisle_clearance_m, open_floor_ratio).
    """
    cell = 0.15
    nx = max(6, int(round(room_length / cell)))
    nz = max(6, int(round(room_width / cell)))
    grid = np.zeros((nx, nz), dtype=bool)  # True = occupied at walking height

    half_l = room_length / 2.0
    half_w = room_width / 2.0

    xs = np.linspace(-half_l + cell * 0.5, half_l - cell * 0.5, nx)
    zs = np.linspace(-half_w + cell * 0.5, half_w - cell * 0.5, nz)

    for item in items:
        y = float(item.get("y", 0.0))
        h = float(item["height"])
        # Wall-mounted upper cabinets >= 1.35m don't block floor walking space
        if y >= 1.35 or (y + h) <= 0.05:
            continue
        cx = float(item["x"])
        cz = float(item["z"])
        w = float(item["width"])
        d = float(item["depth"])
        rot = float(item.get("rotation_y", 0.0))
        cos_r = math.cos(-rot)
        sin_r = math.sin(-rot)

        # Quick AABB filter before OBB cell marking
        min_x, max_x, min_z, max_z = get_obb_aabb_2d(cx, cz, w, d, rot)
        ix0 = max(0, int((min_x + half_l) / cell) - 1)
        ix1 = min(nx - 1, int((max_x + half_l) / cell) + 1)
        iz0 = max(0, int((min_z + half_w) / cell) - 1)
        iz1 = min(nz - 1, int((max_z + half_w) / cell) + 1)

        hw = w / 2.0
        hd = d / 2.0
        for ix in range(ix0, ix1 + 1):
            dx = xs[ix] - cx
            for iz in range(iz0, iz1 + 1):
                dz = zs[iz] - cz
                lx = dx * cos_r + dz * sin_r
                lz = -dx * sin_r + dz * cos_r
                if abs(lx) <= hw and abs(lz) <= hd:
                    grid[ix, iz] = True

    free_cells = int(np.sum(~grid))
    open_floor_ratio = free_cells / float(nx * nz)

    # Check largest open corridor radius via distance transform approximation
    if free_cells == 0:
        return 0.0, 0.0

    # Distance from each free cell to nearest occupied cell or wall
    occ_coords = np.argwhere(grid)
    free_coords = np.argwhere(~grid)

    if len(occ_coords) == 0:
        return min(room_length, room_width), 1.0

    # Sample up to 160 free cells for fast estimation during optimization
    if len(free_coords) > 160:
        step = max(1, len(free_coords) // 160)
        sample_free = free_coords[::step]
    else:
        sample_free = free_coords

    # Distance to nearest obstacle per sampled free cell
    diffs = sample_free[:, None, :] - occ_coords[None, :, :]
    dists_to_occ = np.sqrt(np.min(np.sum(diffs ** 2, axis=2), axis=1)) * cell

    # Also compute wall distance for sampled cells
    wall_dx = np.minimum(sample_free[:, 0] + 0.5, nx - 0.5 - sample_free[:, 0]) * cell
    wall_dz = np.minimum(sample_free[:, 1] + 0.5, nz - 0.5 - sample_free[:, 1]) * cell
    # We want aisle width across the room's walkable corridor (approx 2 * max clear radius)
    max_clear_radius = float(np.percentile(dists_to_occ, 85)) if len(dists_to_occ) else 0.0
    approx_aisle_width = min(min(room_length, room_width), max_clear_radius * 1.8)

    # Also check door entry reachability: cells near door should be free
    doors = [o for o in openings if o.get("opening_type") == "door"]
    if doors:
        door = doors[0]
        r_min_x, r_max_x, r_min_z, r_max_z = get_opening_clearance_rect(
            room_length,
            room_width,
            door["wall"],
            float(door["offset_along_wall"]),
            float(door["width"]),
            0.45,
        )
        dcx = (r_min_x + r_max_x) / 2.0
        dcz = (r_min_z + r_max_z) / 2.0
        dix = min(nx - 1, max(0, int((dcx + half_l) / cell)))
        diz = min(nz - 1, max(0, int((dcz + half_w) / cell)))
        if grid[dix, diz]:
            approx_aisle_width = min(approx_aisle_width, 0.35)

    # Check narrow gaps between opposing furniture items (potential pinch points)
    # If two items don't collide, check if they leave a tiny 0.08m..0.75m pinch gap in the middle
    pinch_penalty_width = approx_aisle_width
    for i in range(len(items)):
        a = items[i]
        if float(a.get("y", 0.0)) >= 1.35:
            continue
        for j in range(i + 1, len(items)):
            b = items[j]
            if float(b.get("y", 0.0)) >= 1.35:
                continue
            ax0, ax1, az0, az1 = get_obb_aabb_2d(
                float(a["x"]), float(a["z"]), float(a["width"]), float(a["depth"]), float(a.get("rotation_y", 0.0))
            )
            bx0, bx1, bz0, bz1 = get_obb_aabb_2d(
                float(b["x"]), float(b["z"]), float(b["width"]), float(b["depth"]), float(b.get("rotation_y", 0.0))
            )
            gap_x = max(0.0, max(bx0 - ax1, ax0 - bx1))
            gap_z = max(0.0, max(bz0 - az1, az0 - bz1))
            gap = math.hypot(gap_x, gap_z)
            # Only flag walkway pinch if both items sit away from walls (e.g., island vs counter)
            a_wall = min_wall_distance(float(a["x"]), float(a["z"]), float(a["width"]), float(a["depth"]), float(a.get("rotation_y", 0.0)), room_length, room_width)
            b_wall = min_wall_distance(float(b["x"]), float(b["z"]), float(b["width"]), float(b["depth"]), float(b.get("rotation_y", 0.0)), room_length, room_width)
            if (a_wall > 0.4 or b_wall > 0.4) and 0.12 < gap < 0.85:
                pinch_penalty_width = min(pinch_penalty_width, gap)

    return round(pinch_penalty_width, 2), round(open_floor_ratio, 3)


def validate_and_score_layout(
    room: dict[str, Any],
    openings: list[dict[str, Any]],
    items: list[dict[str, Any]],
    catalog_map: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Evaluate a room layout for:
      1. Furniture-to-furniture & furniture-to-wall/ceiling collisions
      2. Door & window obstruction
      3. Appliance front-clearance & walking space
      4. Kitchen workflow ergonomics (work triangle, wall-hugging cabinets/appliances)
      5. Space utilization efficiency
    """
    room_length = float(room["length"])
    room_width = float(room["width"])
    room_height = float(room["height"])
    half_l = room_length / 2.0
    half_w = room_width / 2.0

    warnings: list[dict[str, Any]] = []
    collision_count = 0
    out_of_bounds_count = 0
    door_block_count = 0
    window_block_count = 0
    clearance_issue_count = 0

    # 1. Wall & ceiling bounds checks
    for idx, item in enumerate(items):
        key = _item_key(item, idx)
        label = item["label"]
        cx = float(item["x"])
        cy = float(item.get("y", 0.0))
        cz = float(item["z"])
        w = float(item["width"])
        d = float(item["depth"])
        h = float(item["height"])
        rot = float(item.get("rotation_y", 0.0))

        min_x, max_x, min_z, max_z = get_obb_aabb_2d(cx, cz, w, d, rot)
        exceeds_x = min_x < -half_l - 0.01 or max_x > half_l + 0.01
        exceeds_z = min_z < -half_w - 0.01 or max_z > half_w + 0.01
        exceeds_y = cy < -0.01 or (cy + h) > room_height + 0.01

        if exceeds_x or exceeds_z or exceeds_y:
            out_of_bounds_count += 1
            warnings.append(
                {
                    "code": "WALL_BOUNDARY_OVERLAP",
                    "severity": "error",
                    "message": f"'{label}' extends outside the room walls or ceiling boundary.",
                    "affected_item_ids": [key],
                    "affected_labels": [label],
                    "details": {
                        "min_x": round(min_x, 2),
                        "max_x": round(max_x, 2),
                        "min_z": round(min_z, 2),
                        "max_z": round(max_z, 2),
                    },
                }
            )

    # 2. Item-to-item 3D collision checks
    for i in range(len(items)):
        a = items[i]
        box_a = (
            float(a["x"]),
            float(a["z"]),
            float(a["width"]),
            float(a["depth"]),
            float(a.get("rotation_y", 0.0)),
        )
        ya, ha = float(a.get("y", 0.0)), float(a["height"])
        for j in range(i + 1, len(items)):
            b = items[j]
            yb, hb = float(b.get("y", 0.0)), float(b["height"])
            if not vertical_overlap(ya, ha, yb, hb):
                continue
            box_b = (
                float(b["x"]),
                float(b["z"]),
                float(b["width"]),
                float(b["depth"]),
                float(b.get("rotation_y", 0.0)),
            )
            if obbs_overlap_2d(box_a, box_b, margin=-0.01):
                collision_count += 1
                warnings.append(
                    {
                        "code": "FURNITURE_COLLISION",
                        "severity": "error",
                        "message": f"'{a['label']}' overlaps with '{b['label']}'.",
                        "affected_item_ids": [_item_key(a, i), _item_key(b, j)],
                        "affected_labels": [a["label"], b["label"]],
                        "details": {},
                    }
                )

    # 3. Door and window obstruction checks
    for opening in openings:
        otype = opening["opening_type"]
        olabel = opening.get("label") or f"{opening['wall'].title()} {otype}"
        clearance_depth = float(
            opening.get("clearance_depth", 0.95 if otype == "door" else 0.45)
        )
        min_x, max_x, min_z, max_z = get_opening_clearance_rect(
            room_length,
            room_width,
            opening["wall"],
            float(opening["offset_along_wall"]),
            float(opening["width"]),
            clearance_depth,
        )
        opening_obb = rect_to_obb(min_x, max_x, min_z, max_z)
        o_sill = float(opening.get("sill_height", 0.0))
        o_top = o_sill + float(opening["height"])

        for idx, item in enumerate(items):
            cy = float(item.get("y", 0.0))
            item_top = cy + float(item["height"])
            item_obb = (
                float(item["x"]),
                float(item["z"]),
                float(item["width"]),
                float(item["depth"]),
                float(item.get("rotation_y", 0.0)),
            )
            if not obbs_overlap_2d(opening_obb, item_obb, margin=-0.02):
                continue

            if otype == "door":
                if vertical_overlap(cy, float(item["height"]), 0.0, o_top):
                    door_block_count += 1
                    warnings.append(
                        {
                            "code": "DOOR_BLOCKED",
                            "severity": "error",
                            "message": f"'{item['label']}' blocks the {olabel} entrance/swing clearance.",
                            "affected_item_ids": [_item_key(item, idx)],
                            "affected_labels": [item["label"]],
                            "details": {"opening": olabel, "wall": opening["wall"]},
                        }
                    )
            else:  # window
                # Allow low base counters/sinks under a window if top <= sill_height + 0.03
                if item_top > o_sill + 0.03 and cy < o_top:
                    window_block_count += 1
                    warnings.append(
                        {
                            "code": "WINDOW_BLOCKED",
                            "severity": "warning",
                            "message": (
                                f"'{item['label']}' (top {item_top:.2f}m) obstructs {olabel} "
                                f"(sill {o_sill:.2f}m)."
                            ),
                            "affected_item_ids": [_item_key(item, idx)],
                            "affected_labels": [item["label"]],
                            "details": {"opening": olabel, "wall": opening["wall"]},
                        }
                    )

    # 4. Appliance & cabinet front-access clearance checks
    for i, item in enumerate(items):
        cat_info = (catalog_map or {}).get(int(item["catalog_item_id"]), {})
        req_front = float(cat_info.get("clearance_front", 0.70))
        is_wall_mounted = bool(cat_info.get("wall_mounted", False)) or float(item.get("y", 0.0)) >= 1.2
        if req_front <= 0.1 or is_wall_mounted:
            continue

        front_obb = get_front_clearance_box(
            float(item["x"]),
            float(item["z"]),
            float(item["width"]),
            float(item["depth"]),
            float(item.get("rotation_y", 0.0)),
            req_front,
        )
        # Check if front clearance zone hits a wall
        fmin_x, fmax_x, fmin_z, fmax_z = get_obb_aabb_2d(*front_obb)
        if fmin_x < -half_l - 0.02 or fmax_x > half_l + 0.02 or fmin_z < -half_w - 0.02 or fmax_z > half_w + 0.02:
            clearance_issue_count += 1
            warnings.append(
                {
                    "code": "APPLIANCE_FACING_WALL",
                    "severity": "warning",
                    "message": (
                        f"'{item['label']}' faces too close to a wall, leaving less than "
                        f"{req_front:.2f}m front access space."
                    ),
                    "affected_item_ids": [_item_key(item, i)],
                    "affected_labels": [item["label"]],
                    "details": {"required_clearance": req_front},
                }
            )
            continue

        # Check if front clearance zone is blocked by another non-wall-mounted item
        for j, other in enumerate(items):
            if i == j:
                continue
            if float(other.get("y", 0.0)) >= 1.25:
                continue
            # Chairs in front of a dining table are intentional, skip table-chair front clearance warning
            other_cat = (catalog_map or {}).get(int(other["catalog_item_id"]), {})
            if (
                cat_info.get("shape_type") == "table" and other_cat.get("shape_type") == "chair"
            ) or (
                cat_info.get("shape_type") == "chair" and other_cat.get("shape_type") == "table"
            ):
                continue

            other_obb = (
                float(other["x"]),
                float(other["z"]),
                float(other["width"]),
                float(other["depth"]),
                float(other.get("rotation_y", 0.0)),
            )
            if obbs_overlap_2d(front_obb, other_obb, margin=-0.04):
                clearance_issue_count += 1
                warnings.append(
                    {
                        "code": "INSUFFICIENT_FRONT_CLEARANCE",
                        "severity": "warning",
                        "message": (
                            f"'{other['label']}' encroaches on the {req_front:.2f}m working "
                            f"clearance in front of '{item['label']}'."
                        ),
                        "affected_item_ids": [_item_key(item, i), _item_key(other, j)],
                        "affected_labels": [item["label"], other["label"]],
                        "details": {"required_clearance": req_front},
                    }
                )
                break

    # 5. Walking space / aisle clearance check
    min_aisle_m, open_floor_ratio = _compute_walkway_metrics(
        room_length, room_width, items, openings
    )
    if len(items) > 0 and min_aisle_m < 0.85:
        clearance_issue_count += 1
        warnings.append(
            {
                "code": "NARROW_WALKWAY",
                "severity": "warning",
                "message": (
                    f"Insufficient walking clearance (~{min_aisle_m:.2f}m detected; "
                    "recommended >= 0.90m clear aisle)."
                ),
                "affected_item_ids": [],
                "affected_labels": [],
                "details": {"estimated_aisle_m": min_aisle_m, "open_floor_ratio": open_floor_ratio},
            }
        )

    # 6. Compute component scores (0 - 100)
    collision_score = max(0.0, 100.0 - collision_count * 35.0 - out_of_bounds_count * 30.0)
    opening_access_score = max(0.0, 100.0 - door_block_count * 45.0 - window_block_count * 20.0)
    aisle_bonus = min(100.0, (min_aisle_m / 1.1) * 100.0) if len(items) else 100.0
    clearance_score = max(0.0, min(100.0, aisle_bonus - clearance_issue_count * 16.0))

    # Ergonomics score: kitchen work triangle (sink, stove, fridge) + wall alignment
    ergonomics_score = _compute_ergonomics_score(
        room_length, room_width, items, openings, catalog_map or {}
    )

    # Space efficiency: balance between usable floor & practical furnishing
    if not items:
        space_efficiency_score = 50.0
    else:
        occupied_ratio = 1.0 - open_floor_ratio
        # Ideal kitchen footprint coverage is around 28% - 58%
        if 0.25 <= occupied_ratio <= 0.58:
            space_efficiency_score = 95.0
        elif occupied_ratio < 0.25:
            space_efficiency_score = max(55.0, 65.0 + occupied_ratio * 120.0)
        else:
            space_efficiency_score = max(25.0, 95.0 - (occupied_ratio - 0.58) * 180.0)

    total_score = (
        0.30 * collision_score
        + 0.25 * opening_access_score
        + 0.20 * clearance_score
        + 0.15 * ergonomics_score
        + 0.10 * space_efficiency_score
    )

    has_errors = any(w["severity"] == "error" for w in warnings)
    return {
        "valid": not has_errors,
        "layout_score": round(total_score, 1),
        "score_breakdown": {
            "total_score": round(total_score, 1),
            "collision_score": round(collision_score, 1),
            "opening_access_score": round(opening_access_score, 1),
            "clearance_score": round(clearance_score, 1),
            "ergonomics_score": round(ergonomics_score, 1),
            "space_efficiency_score": round(space_efficiency_score, 1),
        },
        "warnings": warnings,
    }


def _compute_ergonomics_score(
    room_length: float,
    room_width: float,
    items: list[dict[str, Any]],
    openings: list[dict[str, Any]],
    catalog_map: dict[int, dict[str, Any]],
) -> float:
    if not items:
        return 70.0

    score = 78.0
    wall_items_count = 0
    wall_hug_hits = 0

    sinks: list[dict[str, Any]] = []
    stoves: list[dict[str, Any]] = []
    fridges: list[dict[str, Any]] = []

    for item in items:
        cat = catalog_map.get(int(item["catalog_item_id"]), {})
        shape = cat.get("shape_type", "")
        if shape == "sink":
            sinks.append(item)
        elif shape == "stove":
            stoves.append(item)
        elif shape == "fridge":
            fridges.append(item)

        if shape in {"cabinet", "wall_cabinet", "sink", "stove", "fridge", "rack"}:
            wall_items_count += 1
            wd = min_wall_distance(
                float(item["x"]),
                float(item["z"]),
                float(item["width"]),
                float(item["depth"]),
                float(item.get("rotation_y", 0.0)),
                room_length,
                room_width,
            )
            if wd <= 0.12:
                wall_hug_hits += 1

    if wall_items_count > 0:
        wall_ratio = wall_hug_hits / wall_items_count
        score += (wall_ratio - 0.5) * 20.0

    # Kitchen work triangle evaluation (Sink, Stove, Fridge)
    if sinks and stoves:
        d_ss = dist_2d(float(sinks[0]["x"]), float(sinks[0]["z"]), float(stoves[0]["x"]), float(stoves[0]["z"]))
        if 1.1 <= d_ss <= 2.8:
            score += 6.0
        elif d_ss < 0.7:
            score -= 6.0

    if stoves and fridges:
        d_sf = dist_2d(float(stoves[0]["x"]), float(stoves[0]["z"]), float(fridges[0]["x"]), float(fridges[0]["z"]))
        # Heat-producing stove shouldn't touch refrigerator directly
        if d_sf >= 1.15 and d_sf <= 3.4:
            score += 6.0
        elif d_sf < 0.9:
            score -= 8.0

    if sinks and fridges:
        d_skf = dist_2d(float(sinks[0]["x"]), float(sinks[0]["z"]), float(fridges[0]["x"]), float(fridges[0]["z"]))
        if 1.2 <= d_skf <= 3.2:
            score += 5.0

    # Bonus if sink is near a window
    windows = [o for o in openings if o.get("opening_type") == "window"]
    if sinks and windows:
        w0 = windows[0]
        r_min_x, r_max_x, r_min_z, r_max_z = get_opening_clearance_rect(
            room_length, room_width, w0["wall"], float(w0["offset_along_wall"]), float(w0["width"]), 0.8
        )
        wcx = (r_min_x + r_max_x) / 2.0
        wcz = (r_min_z + r_max_z) / 2.0
        if dist_2d(float(sinks[0]["x"]), float(sinks[0]["z"]), wcx, wcz) < 1.1:
            score += 5.0

    return max(0.0, min(100.0, score))
