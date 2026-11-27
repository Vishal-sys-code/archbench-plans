"""Circulation checks: door graph, reachability, door validity."""

from collections import deque
from shapely.geometry import box as shapely_box


def _room_to_box(room: dict):
    return shapely_box(room["x"], room["y"], room["x"] + room["w"], room["y"] + room["h"])


def _rooms_share_wall(
    room_a: dict, room_b: dict, min_length: float = 0.0
) -> tuple[bool, float]:
    """Check if two rooms share a wall segment.

    Returns (shares_wall, shared_length).
    """
    box_a = _room_to_box(room_a)
    box_b = _room_to_box(room_b)
    intersection = box_a.intersection(box_b)

    if intersection.is_empty:
        return False, 0.0

    if intersection.geom_type in ("LineString", "MultiLineString"):
        length = intersection.length
        return length >= min_length - 1e-6, length

    return False, 0.0


def _is_exterior_wall(room: dict, plot: dict) -> bool:
    """Check if any wall of the room is on the plot boundary."""
    x, y, w, h = room["x"], room["y"], room["w"], room["h"]
    pw, ph = plot["width"], plot["height"]
    eps = 1e-6
    return (
        abs(x) < eps
        or abs(y) < eps
        or abs(x + w - pw) < eps
        or abs(y + h - ph) < eps
    )


def build_door_graph(plan: dict, *, include_outside: bool = True) -> dict[str, set[str]]:
    """Build an undirected adjacency graph of rooms connected by doors."""
    rooms = plan.get("rooms", [])
    doors = plan.get("doors", [])
    graph: dict[str, set[str]] = {r["id"]: set() for r in rooms}
    if include_outside:
        graph["outside"] = set()

    for door in doors:
        a, b = door["a"], door["b"]
        if not include_outside and ("outside" in (a, b)):
            continue
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)

    return graph


def reachable_from(graph: dict[str, set[str]], start_nodes: list[str]) -> set[str]:
    """Return all nodes reachable via BFS from any node in start_nodes."""
    visited: set[str] = set()
    queue = deque(start_nodes)
    while queue:
        node = queue.popleft()
        if node in visited:
            continue
        visited.add(node)
        for neighbor in graph.get(node, set()):
            if neighbor not in visited:
                queue.append(neighbor)
    return visited


def check_circulation(plan: dict) -> list[dict]:
    """Run circulation checks. Returns a list of violation dicts."""
    violations = []
    rooms = plan["rooms"]
    doors = plan.get("doors", [])
    plot = plan["plot"]
    room_map = {r["id"]: r for r in rooms}

    # C4: at least one exterior door
    has_exterior_door = any(
        d["a"] == "outside" or d["b"] == "outside" for d in doors
    )
    if not has_exterior_door:
        violations.append({
            "rule": "C4",
            "message": "No exterior door (connection to 'outside') found",
        })

    for door in doors:
        a, b = door["a"], door["b"]
        door_width = door.get("width", 0.9)

        # C3: door width >= 0.8m
        if door_width < 0.8:
            violations.append({
                "rule": "C3",
                "message": f"Door between {a} and {b} is too narrow ({door_width}m < 0.8m)",
                "door": [a, b],
            })

        # C2: rooms must exist and share a wall of sufficient length
        if a != "outside" and b != "outside":
            missing = [rid for rid in (a, b) if rid not in room_map]
            if missing:
                violations.append({
                    "rule": "C2",
                    "message": f"Door between {a} and {b}: unknown room ID(s) {missing}",
                    "door": [a, b],
                })
            else:
                shares, length = _rooms_share_wall(
                    room_map[a], room_map[b], min_length=door_width
                )
                if not shares:
                    violations.append({
                        "rule": "C2",
                        "message": (
                            f"Door between {a} and {b}: rooms don't share "
                            f"a wall >= {door_width}m (shared={length:.2f}m)"
                        ),
                        "door": [a, b],
                    })
        else:
            interior_id = b if a == "outside" else a
            if interior_id not in room_map:
                violations.append({
                    "rule": "C2",
                    "message": f"Exterior door references unknown room '{interior_id}'",
                    "door": [a, b],
                })
            elif not _is_exterior_wall(room_map[interior_id], plot):
                violations.append({
                    "rule": "C2",
                    "message": f"Exterior door to {interior_id}: room has no exterior wall",
                    "door": [a, b],
                })

    # C1: every room reachable from outside via door graph
    graph = build_door_graph(plan, include_outside=True)
    visited = reachable_from(graph, ["outside"])

    for room in rooms:
        if room["id"] not in visited:
            violations.append({
                "rule": "C1",
                "message": f"Room {room['id']} is not reachable from outside",
                "room": room["id"],
            })

    return violations
