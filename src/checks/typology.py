"""Typology-specific checks for housing, museum, and mall plans."""

import re

from .circulation import (
    build_door_graph,
    min_exit_spacing,
    reachable_from,
    shortest_hop_distances,
    walking_distances_to_exits,
)

MAX_EXIT_DISTANCE_M = 60.0
MIN_EXIT_SPACING_M = 5.0


def _count_rooms_by_type(rooms: list[dict], room_type: str) -> int:
    return sum(1 for r in rooms if r["type"] == room_type)


def _rooms_of_type(rooms: list[dict], room_type: str) -> list[dict]:
    return [r for r in rooms if r["type"] == room_type]


def _natural_id_key(room: dict) -> tuple:
    """Sort key splitting text and numeric suffixes (e.g. gallery_2 < gallery_10)."""
    parts = re.split(r"(\d+)", room["id"])
    return tuple(int(p) if p.isdigit() else p.lower() for p in parts)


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


def _wall_is_exterior(room: dict, wall: str, plot: dict) -> bool:
    """Return True if the specified wall ('north'|'south'|'east'|'west') lies on plot boundary."""
    eps = 1e-6
    x, y, w, h = room["x"], room["y"], room["w"], room["h"]
    pw, ph = plot["width"], plot["height"]
    if wall == "west":
        return abs(x) < eps
    if wall == "south":
        return abs(y) < eps
    if wall == "east":
        return abs(x + w - pw) < eps
    if wall == "north":
        return abs(y + h - ph) < eps
    return False


def _door_pairs(plan: dict) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for door in plan.get("doors", []):
        pairs.add((door["a"], door["b"]))
        pairs.add((door["b"], door["a"]))
    return pairs


def _check_exit_distance(plan: dict, rule_id: str, max_dist: float = MAX_EXIT_DISTANCE_M) -> list[dict]:
    """Check walking-path exit distance on the door graph for every room."""
    violations = []
    distances = walking_distances_to_exits(plan)
    for room in plan.get("rooms", []):
        rid = room["id"]
        if rid not in distances:
            continue  # Unreachable rooms are already flagged by C1 / M4 / ML5
        if distances[rid] > max_dist + 1e-6:
            violations.append({
                "rule": rule_id,
                "message": (
                    f"Room {rid} exit walking distance {distances[rid]:.1f}m "
                    f"> {max_dist:.1f}m limit"
                ),
                "room": rid,
            })
    return violations


def check_housing(plan: dict) -> list[dict]:
    """Housing-specific checks (H1–H7)."""
    violations = []
    rooms = plan["rooms"]
    plot = plan["plot"]
    windows = plan.get("windows", [])
    room_map = {r["id"]: r for r in rooms}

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

    # H6: every bedroom must have at least one exterior window declared
    exterior_window_rooms: set[str] = set()
    for win in windows:
        rid = win.get("room")
        if rid in room_map and _wall_is_exterior(room_map[rid], win.get("wall", ""), plot):
            exterior_window_rooms.add(rid)
    for bedroom in _rooms_of_type(rooms, "bedroom"):
        if bedroom["id"] not in exterior_window_rooms:
            violations.append({
                "rule": "H6",
                "message": f"Bedroom {bedroom['id']} has no declared exterior window",
                "room": bedroom["id"],
            })

    # H7: bathroom privacy (must not open directly via door to living, dining, or kitchen)
    pairs = _door_pairs(plan)
    public_food_or_living = [r for r in rooms if r["type"] in ("living", "dining", "kitchen")]
    for bath in _rooms_of_type(rooms, "bathroom"):
        for pub in public_food_or_living:
            if (bath["id"], pub["id"]) in pairs:
                violations.append({
                    "rule": "H7",
                    "message": (
                        f"Bathroom {bath['id']} opens directly to "
                        f"{pub['type']} {pub['id']} (privacy violation)"
                    ),
                    "rooms": [bath["id"], pub["id"]],
                })

    return violations


def check_museum(plan: dict) -> list[dict]:
    """Museum-specific checks (M1–M7)."""
    violations = []
    rooms = plan["rooms"]

    # M1: required rooms
    galleries = _rooms_of_type(rooms, "gallery")
    exhibits = _rooms_of_type(rooms, "exhibit")
    gallery_rooms = galleries + exhibits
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
    interior_graph = build_door_graph(plan, include_outside=False)
    if lobbies:
        from_lobby = reachable_from(interior_graph, list(lobby_ids))
        for gr in gallery_rooms:
            if gr["id"] not in from_lobby:
                violations.append({
                    "rule": "M4",
                    "message": f"Gallery/exhibit {gr['id']} is not reachable from the lobby",
                    "room": gr["id"],
                })

    # M5: gallery sequence — shortest route from lobby passes galleries in briefed order
    ordered_galleries = sorted(galleries, key=_natural_id_key)
    if lobbies and len(ordered_galleries) >= 2:
        lobby_dists = shortest_hop_distances(interior_graph, list(lobby_ids))
        for idx in range(1, len(ordered_galleries)):
            prev_g = ordered_galleries[idx - 1]["id"]
            curr_g = ordered_galleries[idx]["id"]
            if prev_g not in lobby_dists or curr_g not in lobby_dists:
                continue  # Already flagged by M4
            d_prev = lobby_dists[prev_g]
            d_curr = lobby_dists[curr_g]
            between_dists = shortest_hop_distances(interior_graph, [prev_g])
            d_step = between_dists.get(curr_g)
            if not (d_prev < d_curr and d_step is not None and d_prev + d_step == d_curr):
                violations.append({
                    "rule": "M5",
                    "message": (
                        f"Gallery sequence broken: shortest route from lobby to {curr_g} "
                        f"(hops={d_curr}) does not pass through {prev_g} (hops={d_prev})"
                    ),
                    "rooms": [prev_g, curr_g],
                })

    # M6: staff areas separated from public spaces
    pairs = _door_pairs(plan)
    staff_rooms = [r for r in rooms if r["type"] in ("office", "storage", "service", "mechanical")]
    public_rooms = [r for r in rooms if r["type"] in ("lobby", "reception", "gallery", "exhibit")]
    for st in staff_rooms:
        for pub in public_rooms:
            if (st["id"], pub["id"]) in pairs:
                violations.append({
                    "rule": "M6",
                    "message": (
                        f"Staff room {st['id']} ({st['type']}) opens directly "
                        f"to public space {pub['id']} ({pub['type']})"
                    ),
                    "rooms": [st["id"], pub["id"]],
                })

    # M7: exit travel distance <= 60m
    violations.extend(_check_exit_distance(plan, "M7"))

    return violations


def check_mall(plan: dict) -> list[dict]:
    """Mall-specific checks (ML1–ML8)."""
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
    interior_graph = build_door_graph(plan, include_outside=False)
    shops = _rooms_of_type(rooms, "retail") + _rooms_of_type(rooms, "anchor")
    if entrances:
        from_entrance = reachable_from(interior_graph, list(entrance_ids))
        for unit in shops:
            if unit["id"] not in from_entrance:
                violations.append({
                    "rule": "ML5",
                    "message": f"{unit['type'].title()} unit {unit['id']} is not reachable from the entrance",
                    "room": unit["id"],
                })

    # ML6: every shop (retail/anchor) has a direct door to a circulation space
    circ_ids = {
        r["id"] for r in rooms if r["type"] in ("corridor", "entrance", "lobby", "courtyard")
    }
    for unit in shops:
        neighbors = interior_graph.get(unit["id"], set())
        if not (neighbors & circ_ids):
            violations.append({
                "rule": "ML6",
                "message": (
                    f"{unit['type'].title()} unit {unit['id']} has no direct door "
                    f"to a circulation space (corridor/entrance/lobby/courtyard)"
                ),
                "room": unit["id"],
            })

    # ML7: service route separated from entrance, lobby, and food_court
    pairs = _door_pairs(plan)
    service_rooms = [r for r in rooms if r["type"] in ("service", "storage", "mechanical")]
    front_rooms = [r for r in rooms if r["type"] in ("entrance", "lobby", "food_court")]
    for svc in service_rooms:
        for front in front_rooms:
            if (svc["id"], front["id"]) in pairs:
                violations.append({
                    "rule": "ML7",
                    "message": (
                        f"Service room {svc['id']} ({svc['type']}) opens directly "
                        f"to {front['type']} {front['id']}"
                    ),
                    "rooms": [svc["id"], front["id"]],
                })

    # ML8: exit travel distance <= 60m and exit spacing >= 5m when multiple exits exist
    violations.extend(_check_exit_distance(plan, "ML8"))
    spacing = min_exit_spacing(plan)
    if spacing is not None and spacing < MIN_EXIT_SPACING_M - 1e-6:
        violations.append({
            "rule": "ML8",
            "message": (
                f"Exterior exits are too close together "
                f"(spacing={spacing:.2f}m < {MIN_EXIT_SPACING_M}m)"
            ),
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
