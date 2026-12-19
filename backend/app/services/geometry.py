import math
from typing import Iterable


def get_obb_corners_2d(
    cx: float, cz: float, width: float, depth: float, rotation_y: float
) -> list[tuple[float, float]]:
    """Return 4 (x, z) corners of a rotated rectangle centered at (cx, cz)."""
    hw = width / 2.0
    hd = depth / 2.0
    cos_r = math.cos(rotation_y)
    sin_r = math.sin(rotation_y)
    local_corners = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
    corners: list[tuple[float, float]] = []
    for lx, lz in local_corners:
        wx = cx + lx * cos_r + lz * sin_r
        wz = cz - lx * sin_r + lz * cos_r
        corners.append((wx, wz))
    return corners


def get_obb_aabb_2d(
    cx: float, cz: float, width: float, depth: float, rotation_y: float
) -> tuple[float, float, float, float]:
    """Return (min_x, max_x, min_z, max_z) for a rotated box."""
    corners = get_obb_corners_2d(cx, cz, width, depth, rotation_y)
    xs = [p[0] for p in corners]
    zs = [p[1] for p in corners]
    return min(xs), max(xs), min(zs), max(zs)


def obbs_overlap_2d(
    box_a: tuple[float, float, float, float, float],
    box_b: tuple[float, float, float, float, float],
    margin: float = 0.0,
) -> bool:
    """Separating Axis Theorem test for two 2D OBBs: (cx, cz, width, depth, rotation_y)."""
    corners_a = get_obb_corners_2d(
        box_a[0], box_a[1], box_a[2] + margin, box_a[3] + margin, box_a[4]
    )
    corners_b = get_obb_corners_2d(
        box_b[0], box_b[1], box_b[2] + margin, box_b[3] + margin, box_b[4]
    )

    def get_axes(corners: list[tuple[float, float]]) -> list[tuple[float, float]]:
        axes: list[tuple[float, float]] = []
        for i in range(2):
            p1 = corners[i]
            p2 = corners[(i + 1) % 4]
            ex = p2[0] - p1[0]
            ez = p2[1] - p1[1]
            length = math.hypot(ex, ez)
            if length > 1e-8:
                axes.append((-ez / length, ex / length))
        return axes

    for ax, az in get_axes(corners_a) + get_axes(corners_b):
        proj_a = [p[0] * ax + p[1] * az for p in corners_a]
        proj_b = [p[0] * ax + p[1] * az for p in corners_b]
        if max(proj_a) <= min(proj_b) + 1e-4 or max(proj_b) <= min(proj_a) + 1e-4:
            return False
    return True


def vertical_overlap(y_a: float, h_a: float, y_b: float, h_b: float) -> bool:
    """Return True if two vertical intervals [y, y + h] overlap."""
    return (y_a < y_b + h_b - 1e-4) and (y_b < y_a + h_a - 1e-4)


def get_front_clearance_box(
    cx: float,
    cz: float,
    width: float,
    depth: float,
    rotation_y: float,
    clearance_depth: float,
) -> tuple[float, float, float, float, float]:
    """Return OBB for the space directly in front (+Z local) of an object."""
    local_offset_z = depth / 2.0 + clearance_depth / 2.0
    sin_r = math.sin(rotation_y)
    cos_r = math.cos(rotation_y)
    fx = cx + local_offset_z * sin_r
    fz = cz + local_offset_z * cos_r
    return (fx, fz, max(0.35, width * 0.85), clearance_depth, rotation_y)


def get_opening_clearance_rect(
    room_length: float,
    room_width: float,
    wall: str,
    offset_along_wall: float,
    opening_width: float,
    clearance_depth: float,
) -> tuple[float, float, float, float]:
    """
    Return (min_x, max_x, min_z, max_z) for an opening's inward clearance zone.
    Coordinate system:
      X in [-room_length/2, +room_length/2]
      Z in [-room_width/2, +room_width/2]
      north wall: z = -room_width/2, offset runs West->East (-L/2 -> +L/2)
      south wall: z = +room_width/2, offset runs West->East (-L/2 -> +L/2)
      west wall:  x = -room_length/2, offset runs North->South (-W/2 -> +W/2)
      east wall:  x = +room_length/2, offset runs North->South (-W/2 -> +W/2)
    """
    half_l = room_length / 2.0
    half_w = room_width / 2.0
    if wall == "north":
        min_x = -half_l + offset_along_wall
        max_x = min_x + opening_width
        min_z = -half_w
        max_z = -half_w + clearance_depth
    elif wall == "south":
        min_x = -half_l + offset_along_wall
        max_x = min_x + opening_width
        min_z = half_w - clearance_depth
        max_z = half_w
    elif wall == "west":
        min_x = -half_l
        max_x = -half_l + clearance_depth
        min_z = -half_w + offset_along_wall
        max_z = min_z + opening_width
    else:  # east
        min_x = half_l - clearance_depth
        max_x = half_l
        min_z = -half_w + offset_along_wall
        max_z = min_z + opening_width
    return min_x, max_x, min_z, max_z


def rect_to_obb(min_x: float, max_x: float, min_z: float, max_z: float) -> tuple[float, float, float, float, float]:
    return (
        (min_x + max_x) / 2.0,
        (min_z + max_z) / 2.0,
        max(0.01, max_x - min_x),
        max(0.01, max_z - min_z),
        0.0,
    )


def dist_2d(ax: float, az: float, bx: float, bz: float) -> float:
    return math.hypot(ax - bx, az - bz)


def min_wall_distance(
    cx: float, cz: float, width: float, depth: float, rotation_y: float, room_length: float, room_width: float
) -> float:
    min_x, max_x, min_z, max_z = get_obb_aabb_2d(cx, cz, width, depth, rotation_y)
    half_l = room_length / 2.0
    half_w = room_width / 2.0
    return min(
        abs(min_x - (-half_l)),
        abs(half_l - max_x),
        abs(min_z - (-half_w)),
        abs(half_w - max_z),
    )


def average_pair_distance(points: Iterable[tuple[float, float]]) -> float:
    pts = list(points)
    if len(pts) < 2:
        return 0.0
    total = 0.0
    count = 0
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            total += dist_2d(pts[i][0], pts[i][1], pts[j][0], pts[j][1])
            count += 1
    return total / count if count else 0.0
