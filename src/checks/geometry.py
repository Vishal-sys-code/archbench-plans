"""Geometry checks: overlap, bounds, area, minimum dimensions."""

from shapely.geometry import box as shapely_box
from shapely.geometry import Polygon


def _room_to_box(room: dict) -> Polygon:
    """Convert a room dict to a Shapely box (minx, miny, maxx, maxy)."""
    return shapely_box(room["x"], room["y"], room["x"] + room["w"], room["y"] + room["h"])


def check_geometry(
    plan: dict,
    *,
    area_tolerance: float = 0.15,
    overlap_tolerance: float = 1e-6,
) -> list[dict]:
    """Run all geometry checks on a plan.

    Returns a list of violation dicts: {"rule": "G1", "message": "...", "room": "r1"}.
    """
    violations = []
    plot = plan["plot"]
    rooms = plan["rooms"]
    plot_box = shapely_box(0, 0, plot["width"], plot["height"])

    for room in rooms:
        rid = room["id"]

        # G1: positive dimensions
        if room["w"] <= 0 or room["h"] <= 0:
            violations.append({
                "rule": "G1",
                "message": f"Room {rid} has non-positive dimensions",
                "room": rid,
            })

        # G5: minimum dimension 1.5 m
        if room["w"] < 1.5 or room["h"] < 1.5:
            violations.append({
                "rule": "G5",
                "message": f"Room {rid} has a side < 1.5m (w={room['w']}, h={room['h']})",
                "room": rid,
            })

        # G3: contained within plot
        room_box = _room_to_box(room)
        if not plot_box.contains(room_box):
            violations.append({
                "rule": "G3",
                "message": f"Room {rid} extends outside the plot",
                "room": rid,
            })

    # G2: no overlaps (pairwise)
    for i in range(len(rooms)):
        for j in range(i + 1, len(rooms)):
            box_i = _room_to_box(rooms[i])
            box_j = _room_to_box(rooms[j])
            intersection = box_i.intersection(box_j)
            if intersection.area > overlap_tolerance:
                violations.append({
                    "rule": "G2",
                    "message": (
                        f"Rooms {rooms[i]['id']} and {rooms[j]['id']} "
                        f"overlap (area={intersection.area:.4f} m²)"
                    ),
                    "rooms": [rooms[i]["id"], rooms[j]["id"]],
                })

    # G4: sum of room areas <= plot area
    total_room_area = sum(r["w"] * r["h"] for r in rooms)
    plot_area = plot["width"] * plot["height"]
    if total_room_area > plot_area + 1e-6:
        violations.append({
            "rule": "G4",
            "message": (
                f"Total room area ({total_room_area:.1f} m²) "
                f"exceeds plot area ({plot_area:.1f} m²)"
            ),
        })

    # G6: total room area within ±15% of target plot area
    min_target = plot_area * (1.0 - area_tolerance)
    max_target = plot_area * (1.0 + area_tolerance)
    if total_room_area < min_target - 1e-6 or total_room_area > max_target + 1e-6:
        violations.append({
            "rule": "G6",
            "message": (
                f"Total room area ({total_room_area:.1f} m²) outside "
                f"±{int(area_tolerance * 100)}% of target plot area ({plot_area:.1f} m²)"
            ),
        })

    return violations
