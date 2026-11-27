"""Adjacency checks: required and forbidden neighbors."""

from shapely.geometry import box as shapely_box

MIN_ADJACENCY_LENGTH = 0.8


def _room_to_box(room: dict):
    return shapely_box(room["x"], room["y"], room["x"] + room["w"], room["y"] + room["h"])


def _are_adjacent(
    room_a: dict, room_b: dict, *, min_length: float = MIN_ADJACENCY_LENGTH
) -> bool:
    """Two rooms are adjacent if they share a boundary of meaningful length (>= 0.8 m)."""
    box_a = _room_to_box(room_a)
    box_b = _room_to_box(room_b)
    intersection = box_a.intersection(box_b)
    if intersection.is_empty:
        return False
    return (
        intersection.geom_type in ("LineString", "MultiLineString")
        and intersection.length >= min_length - 1e-6
    )


def _is_on_exterior(room: dict, plot: dict) -> bool:
    """Check if room has at least one wall on the plot boundary."""
    x, y, w, h = room["x"], room["y"], room["w"], room["h"]
    pw, ph = plot["width"], plot["height"]
    eps = 1e-6
    return (
        abs(x) < eps
        or abs(y) < eps
        or abs(x + w - pw) < eps
        or abs(y + h - ph) < eps
    )


def _get_rooms_by_type(rooms: list[dict], room_type: str) -> list[dict]:
    return [r for r in rooms if r["type"] == room_type]


def check_adjacency(
    plan: dict, *, min_adjacency_length: float = MIN_ADJACENCY_LENGTH
) -> list[dict]:
    """Run adjacency checks. Returns a list of violation dicts."""
    violations = []
    rooms = plan["rooms"]
    doors = plan.get("doors", [])
    plot = plan["plot"]

    kitchens = _get_rooms_by_type(rooms, "kitchen")
    bathrooms = _get_rooms_by_type(rooms, "bathroom")
    bedrooms = _get_rooms_by_type(rooms, "bedroom")
    livings = _get_rooms_by_type(rooms, "living")
    dinings = _get_rooms_by_type(rooms, "dining")
    service_rooms = [r for r in rooms if r["type"] in ("service", "storage", "mechanical")]
    entry_rooms = [r for r in rooms if r["type"] in ("entrance", "lobby")]

    # Build a set of door-connected pairs for A2
    door_pairs: set[tuple[str, str]] = set()
    for door in doors:
        door_pairs.add((door["a"], door["b"]))
        door_pairs.add((door["b"], door["a"]))

    # A1: kitchen must be adjacent to dining or living room
    for kitchen in kitchens:
        adjacent = any(
            _are_adjacent(kitchen, t, min_length=min_adjacency_length) for t in livings + dinings
        )
        if not adjacent:
            violations.append({
                "rule": "A1",
                "message": (
                    f"Kitchen {kitchen['id']} is not adjacent "
                    f"(>= {min_adjacency_length}m shared wall) to any living or dining room"
                ),
                "room": kitchen["id"],
            })

    # A2: bathroom must not open directly to kitchen (via door)
    for bathroom in bathrooms:
        for kitchen in kitchens:
            if (bathroom["id"], kitchen["id"]) in door_pairs:
                violations.append({
                    "rule": "A2",
                    "message": (
                        f"Bathroom {bathroom['id']} opens directly "
                        f"to kitchen {kitchen['id']}"
                    ),
                    "rooms": [bathroom["id"], kitchen["id"]],
                })

    # A3: bedrooms must have at least one exterior wall
    for bedroom in bedrooms:
        if not _is_on_exterior(bedroom, plot):
            violations.append({
                "rule": "A3",
                "message": (
                    f"Bedroom {bedroom['id']} has no exterior wall "
                    f"(required for window/egress)"
                ),
                "room": bedroom["id"],
            })

    # A4: service/storage/mechanical rooms must not be adjacent to entrance/lobby
    for svc in service_rooms:
        for entry in entry_rooms:
            if _are_adjacent(svc, entry, min_length=min_adjacency_length):
                violations.append({
                    "rule": "A4",
                    "message": (
                        f"Service room {svc['id']} ({svc['type']}) is adjacent "
                        f"to main entry {entry['id']} ({entry['type']})"
                    ),
                    "rooms": [svc["id"], entry["id"]],
                })

    return violations
