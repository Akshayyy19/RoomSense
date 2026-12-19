import copy
import math
import random
from typing import Any

from .validator import validate_and_score_layout


WALL_ROTATIONS = [0.0, math.pi / 2.0, math.pi, -math.pi / 2.0]


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def _snap_to_wall(
    item: dict[str, Any],
    wall: str,
    room_length: float,
    room_width: float,
    rng: random.Random,
) -> None:
    """Place an item flush against one of the four rectangular walls facing inward."""
    half_l = room_length / 2.0
    half_w = room_width / 2.0
    w = float(item["width"])
    d = float(item["depth"])
    margin = 0.03

    if wall == "north":
        item["rotation_y"] = 0.0
        item["z"] = -half_w + d / 2.0 + margin
        min_x = -half_l + w / 2.0 + margin
        max_x = half_l - w / 2.0 - margin
        if min_x <= max_x:
            item["x"] = round(rng.uniform(min_x, max_x), 2)
    elif wall == "south":
        item["rotation_y"] = math.pi
        item["z"] = half_w - d / 2.0 - margin
        min_x = -half_l + w / 2.0 + margin
        max_x = half_l - w / 2.0 - margin
        if min_x <= max_x:
            item["x"] = round(rng.uniform(min_x, max_x), 2)
    elif wall == "west":
        item["rotation_y"] = math.pi / 2.0
        item["x"] = -half_l + d / 2.0 + margin
        min_z = -half_w + w / 2.0 + margin
        max_z = half_w - w / 2.0 - margin
        if min_z <= max_z:
            item["z"] = round(rng.uniform(min_z, max_z), 2)
    else:  # east
        item["rotation_y"] = -math.pi / 2.0
        item["x"] = half_l - d / 2.0 - margin
        min_z = -half_w + w / 2.0 + margin
        max_z = half_w - w / 2.0 - margin
        if min_z <= max_z:
            item["z"] = round(rng.uniform(min_z, max_z), 2)


def _propose_move(
    state: list[dict[str, Any]],
    movable_indices: list[int],
    room_length: float,
    room_width: float,
    catalog_map: dict[int, dict[str, Any]],
    rng: random.Random,
    temp_ratio: float,
) -> list[dict[str, Any]]:
    candidate = copy.deepcopy(state)
    idx = rng.choice(movable_indices)
    item = candidate[idx]
    cat = catalog_map.get(int(item["catalog_item_id"]), {})
    shape = cat.get("shape_type", "")
    half_l = room_length / 2.0
    half_w = room_width / 2.0

    # Wall-oriented items strongly prefer perimeter wall placement
    wall_preferred = shape in {"cabinet", "wall_cabinet", "sink", "stove", "fridge", "rack"}
    move_roll = rng.random()

    if len(movable_indices) >= 2 and move_roll < 0.14:
        # Swap positions/orientations of two movable items with similar footprints
        other_idx = rng.choice([i for i in movable_indices if i != idx])
        other = candidate[other_idx]
        item["x"], other["x"] = other["x"], item["x"]
        item["z"], other["z"] = other["z"], item["z"]
        item["rotation_y"], other["rotation_y"] = other["rotation_y"], item["rotation_y"]
        return candidate

    if wall_preferred and move_roll < 0.58:
        wall = rng.choice(["north", "south", "east", "west"])
        _snap_to_wall(item, wall, room_length, room_width, rng)
        return candidate

    if move_roll < 0.78:
        # Local spatial perturbation scaled by cooling temperature
        step = 0.25 + 1.15 * temp_ratio
        item["x"] = round(
            _clamp(
                float(item["x"]) + rng.uniform(-step, step),
                -half_l + 0.3,
                half_l - 0.3,
            ),
            2,
        )
        item["z"] = round(
            _clamp(
                float(item["z"]) + rng.uniform(-step, step),
                -half_w + 0.3,
                half_w - 0.3,
            ),
            2,
        )
        if rng.random() < 0.35:
            item["rotation_y"] = rng.choice(WALL_ROTATIONS)
    else:
        # Global reposition inside room bounds
        eff_margin = max(float(item["width"]), float(item["depth"])) / 2.0 + 0.04
        min_x = min(0.0, -half_l + eff_margin)
        max_x = max(0.0, half_l - eff_margin)
        min_z = min(0.0, -half_w + eff_margin)
        max_z = max(0.0, half_w - eff_margin)
        item["x"] = round(rng.uniform(min_x, max_x), 2)
        item["z"] = round(rng.uniform(min_z, max_z), 2)
        item["rotation_y"] = rng.choice(WALL_ROTATIONS)

    return candidate


def _objective_energy(
    eval_result: dict[str, Any],
    strategy: str,
) -> float:
    """
    Higher objective = better layout. Combines total_score with strategy emphasis
    for diverse suggestions.
    """
    b = eval_result["score_breakdown"]
    total = b["total_score"]
    if strategy == "clearance":
        return total + 0.20 * b["clearance_score"] + 0.15 * b["opening_access_score"]
    if strategy == "ergonomics":
        return total + 0.25 * b["ergonomics_score"] + 0.10 * b["space_efficiency_score"]
    return total


def _build_reasons(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    fixed_count: int,
) -> list[str]:
    reasons: list[str] = []
    base_warns = baseline["warnings"]
    cand_warns = candidate["warnings"]

    def count_code(warns: list[dict[str, Any]], code: str) -> int:
        return sum(1 for w in warns if w["code"] == code)

    col_diff = count_code(base_warns, "FURNITURE_COLLISION") - count_code(
        cand_warns, "FURNITURE_COLLISION"
    )
    if col_diff > 0:
        reasons.append(f"Eliminated {col_diff} furniture collision(s).")

    door_diff = count_code(base_warns, "DOOR_BLOCKED") - count_code(
        cand_warns, "DOOR_BLOCKED"
    )
    if door_diff > 0:
        reasons.append("Cleared blocked door swing and entrance pathway.")

    win_diff = count_code(base_warns, "WINDOW_BLOCKED") - count_code(
        cand_warns, "WINDOW_BLOCKED"
    )
    if win_diff > 0:
        reasons.append("Removed tall obstruction in front of window.")

    bb = baseline["score_breakdown"]
    cb = candidate["score_breakdown"]

    if cb["clearance_score"] - bb["clearance_score"] >= 3.0:
        reasons.append(
            f"Improved walking & appliance front clearance (+{cb['clearance_score'] - bb['clearance_score']:.1f} pts)."
        )
    if cb["ergonomics_score"] - bb["ergonomics_score"] >= 3.0:
        reasons.append(
            f"Better kitchen work-triangle & wall alignment (+{cb['ergonomics_score'] - bb['ergonomics_score']:.1f} pts)."
        )
    if cb["space_efficiency_score"] - bb["space_efficiency_score"] >= 3.0:
        reasons.append("Improved floor space utilization.")

    if fixed_count > 0:
        reasons.append(f"Preserved all {fixed_count} user-pinned fixed item(s).")

    if not reasons:
        delta = candidate["layout_score"] - baseline["layout_score"]
        if delta > 0:
            reasons.append(f"Improved overall layout score by +{delta:.1f} points.")
        else:
            reasons.append("Alternative balanced arrangement respecting room boundaries.")

    return reasons


def generate_layout_suggestions(
    room: dict[str, Any],
    openings: list[dict[str, Any]],
    items: list[dict[str, Any]],
    catalog_map: dict[int, dict[str, Any]],
    iterations: int = 450,
    num_suggestions: int = 3,
) -> dict[str, Any]:
    """
    Module 5: Simulated Annealing AI Design Engine.
    Generates ranked alternative arrangements while respecting fixed items.
    """
    baseline = validate_and_score_layout(room, openings, items, catalog_map)
    movable_indices = [i for i, it in enumerate(items) if not it.get("is_fixed", False)]
    fixed_count = len(items) - len(movable_indices)

    if not items or not movable_indices:
        return {
            "baseline_score": baseline["layout_score"],
            "baseline_breakdown": baseline["score_breakdown"],
            "baseline_warnings": baseline["warnings"],
            "suggestions": [
                {
                    "rank": 1,
                    "name": "Current Fixed Layout",
                    "layout_score": baseline["layout_score"],
                    "score_delta": 0.0,
                    "score_breakdown": baseline["score_breakdown"],
                    "warnings": baseline["warnings"],
                    "reasons": [
                        "All items are marked fixed (locked); unlock at least one item to optimize positions."
                        if items
                        else "Add furniture items to generate layout suggestions."
                    ],
                    "items": items,
                }
            ],
        }

    room_length = float(room["length"])
    room_width = float(room["width"])

    strategies = [
        ("balanced", "Balanced Optimal Kitchen", 101),
        ("clearance", "Maximum Walkway & Access", 202),
        ("ergonomics", "Workflow & Work-Triangle Focus", 303),
        ("balanced", "Compact Perimeter Arrangement", 404),
        ("clearance", "Open Circulation Alternative", 505),
    ][:num_suggestions]

    candidates_out: list[dict[str, Any]] = []
    seen_signatures: set[tuple[tuple[float, float], ...]] = set()

    for idx_s, (strategy, label, seed) in enumerate(strategies):
        rng = random.Random(seed + len(items) * 17)
        current_items = copy.deepcopy(items)
        # For chains after the first, start with a gentle wall-snap kick for diversity
        if idx_s > 0:
            for m_idx in movable_indices:
                cat = catalog_map.get(int(current_items[m_idx]["catalog_item_id"]), {})
                if cat.get("shape_type") in {"cabinet", "sink", "stove", "fridge", "rack"}:
                    _snap_to_wall(
                        current_items[m_idx],
                        rng.choice(["north", "south", "east", "west"]),
                        room_length,
                        room_width,
                        rng,
                    )

        current_eval = validate_and_score_layout(room, openings, current_items, catalog_map)
        current_energy = _objective_energy(current_eval, strategy)

        best_items = copy.deepcopy(current_items)
        best_eval = current_eval
        best_energy = current_energy

        t_start = 18.0
        t_end = 0.25

        for step in range(iterations):
            progress = step / max(1, iterations - 1)
            temp = t_start * ((t_end / t_start) ** progress)
            temp_ratio = 1.0 - progress

            prop_items = _propose_move(
                current_items,
                movable_indices,
                room_length,
                room_width,
                catalog_map,
                rng,
                temp_ratio,
            )
            prop_eval = validate_and_score_layout(room, openings, prop_items, catalog_map)
            prop_energy = _objective_energy(prop_eval, strategy)

            delta = prop_energy - current_energy
            if delta >= 0 or rng.random() < math.exp(max(-30.0, delta / temp)):
                current_items = prop_items
                current_eval = prop_eval
                current_energy = prop_energy

                if prop_energy > best_energy:
                    best_items = copy.deepcopy(prop_items)
                    best_eval = prop_eval
                    best_energy = prop_energy

        # Fallback to baseline if SA couldn't beat baseline
        if best_eval["layout_score"] < baseline["layout_score"] - 0.5:
            best_items = copy.deepcopy(items)
            best_eval = baseline

        sig = tuple((round(float(x["x"]), 1), round(float(x["z"]), 1)) for x in best_items)
        if sig in seen_signatures and len(candidates_out) > 0:
            # Slight variation note if identical signature
            pass
        seen_signatures.add(sig)

        candidates_out.append(
            {
                "name": label,
                "layout_score": best_eval["layout_score"],
                "score_delta": round(best_eval["layout_score"] - baseline["layout_score"], 1),
                "score_breakdown": best_eval["score_breakdown"],
                "warnings": best_eval["warnings"],
                "reasons": _build_reasons(baseline, best_eval, fixed_count),
                "items": best_items,
            }
        )

    candidates_out.sort(key=lambda c: c["layout_score"], reverse=True)
    for rank, cand in enumerate(candidates_out, start=1):
        cand["rank"] = rank

    return {
        "baseline_score": baseline["layout_score"],
        "baseline_breakdown": baseline["score_breakdown"],
        "baseline_warnings": baseline["warnings"],
        "suggestions": candidates_out,
    }
