"""Typology-specific checks for housing, museum, and mall plans."""

from .circulation import build_door_graph, reachable_from


def _count_rooms_by_type(rooms: list[dict], room_type: str) -> int:
    return sum(1 for r in rooms if r["type"] == room_type)


def _rooms_of_type(rooms: list[dict], room_type: str) -> list[dict]:
    return [r for r in rooms if r["type"] == room_type]


def _check_min_area(
    rooms: list[dict], room_type: str, min_area: float, rule_id: str
) -> list[dict]:
    """Check that all rooms of a type meet a minimum area."""
    violations = []
    for room in _rooms_of_type(rooms, room_type):
        area = room["w"] * room["h"]
        if area < min_area - 1e-6:
            violations.append({
                "rule": rule_id,
                "message": (
                    f"{room_type.title()} {room['id']} area "
                    f"{area:.1f} m² < {min_area} m² minimum"
                ),
                "room": room["id"],
            })
    return violations


def _has_direct_exterior_door(plan: dict, room_ids: set[str]) -> bool:
    """Return True if any room in room_ids has a door directly to 'outside'."""
    for door in plan.get("doors", []):
        a, b = door["a"], door["b"]
        if (a == "outside" and b in room_ids) or (b == "outside" and a in room_ids):
            return True
    return False


def check_housing(plan: dict) -> list[dict]:
    """Housing-specific checks."""
    violations = []
    rooms = plan["rooms"]

    # H1: required room types
    required = {"bedroom": 1, "bathroom": 1, "kitchen": 1, "living": 1}
    for rtype, min_count in required.items():
        count = _count_rooms_by_type(rooms, rtype)
        if count < min_count:
            violations.append({
                "rule": "H1",
                "message": f"Housing requires at least {min_count} {rtype}(s), found {count}",
            })

    # H2–H5: minimum areas
    violations.extend(_check_min_area(rooms, "bedroom", 7.0, "H2"))
    violations.extend(_check_min_area(rooms, "bathroom", 2.5, "H3"))
    violations.extend(_check_min_area(rooms, "kitchen", 4.0, "H4"))
    violations.extend(_check_min_area(rooms, "living", 12.0, "H5"))

    return violations


def check_museum(plan: dict) -> list[dict]:
    """Museum-specific checks."""
    violations = []
    rooms = plan["rooms"]

    # M1: required rooms
    gallery_rooms = _rooms_of_type(rooms, "gallery") + _rooms_of_type(rooms, "exhibit")
    if len(gallery_rooms) < 2:
        violations.append({
            "rule": "M1",
            "message": f"Museum requires at least 2 gallery/exhibit rooms, found {len(gallery_rooms)}",
        })
    for rtype, min_count in {"lobby": 1, "wc": 1}.items():
        count = _count_rooms_by_type(rooms, rtype)
        if count < min_count:
            violations.append({
                "rule": "M1",
                "message": f"Museum requires at least {min_count} {rtype}(s), found {count}",
            })

    # M2: gallery min area 20 m²
    violations.extend(_check_min_area(rooms, "gallery", 20.0, "M2"))

    # M3: lobby must be directly reachable from outside
    lobbies = _rooms_of_type(rooms, "lobby")
    lobby_ids = {r["id"] for r in lobbies}
    if lobbies and not _has_direct_exterior_door(plan, lobby_ids):
        violations.append({
            "rule": "M3",
            "message": "Museum lobby has no direct door to 'outside'",
        })

    # M4: all gallery/exhibit rooms must be reachable from the lobby via interior doors
    if lobbies:
        interior_graph = build_door_graph(plan, include_outside=False)
        from_lobby = reachable_from(interior_graph, list(lobby_ids))
        for gr in gallery_rooms:
            if gr["id"] not in from_lobby:
                violations.append({
                    "rule": "M4",
                    "message": f"Gallery/exhibit {gr['id']} is not reachable from the lobby",
                    "room": gr["id"],
                })

    return violations


def check_mall(plan: dict) -> list[dict]:
    """Mall-specific checks."""
    violations = []
    rooms = plan["rooms"]

    # ML1: required rooms
    required = {"entrance": 1, "retail": 2, "food_court": 1, "wc": 1, "anchor": 1}
    for rtype, min_count in required.items():
        count = _count_rooms_by_type(rooms, rtype)
        if count < min_count:
            violations.append({
                "rule": "ML1",
                "message": f"Mall requires at least {min_count} {rtype}(s), found {count}",
            })

    # ML2–ML3: minimum areas
    violations.extend(_check_min_area(rooms, "anchor", 50.0, "ML2"))
    violations.extend(_check_min_area(rooms, "retail", 15.0, "ML3"))

    # ML4: entrance must connect to outside
    entrances = _rooms_of_type(rooms, "entrance")
    entrance_ids = {r["id"] for r in entrances}
    if entrances and not _has_direct_exterior_door(plan, entrance_ids):
        violations.append({
            "rule": "ML4",
            "message": "Mall entrance has no direct door to 'outside'",
        })

    # ML5: all retail and anchor units reachable from entrance via interior doors
    if entrances:
        interior_graph = build_door_graph(plan, include_outside=False)
        from_entrance = reachable_from(interior_graph, list(entrance_ids))
        for unit in _rooms_of_type(rooms, "retail") + _rooms_of_type(rooms, "anchor"):
            if unit["id"] not in from_entrance:
                violations.append({
                    "rule": "ML5",
                    "message": f"{unit['type'].title()} unit {unit['id']} is not reachable from the entrance",
                    "room": unit["id"],
                })

    return violations


TYPOLOGY_CHECKERS = {
    "housing": check_housing,
    "museum": check_museum,
    "mall": check_mall,
}


def check_typology(plan: dict, typology: str) -> list[dict]:
    """Run typology-specific checks.

    Args:
        plan: The validated plan dict.
        typology: One of 'housing', 'museum', 'mall'.

    Returns:
        List of violation dicts.
    """
    checker = TYPOLOGY_CHECKERS.get(typology)
    if checker is None:
        return [{"rule": "T0", "message": f"Unknown typology: {typology}"}]
    return checker(plan)
