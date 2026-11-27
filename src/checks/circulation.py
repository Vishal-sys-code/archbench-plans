"""Circulation checks: door graph, reachability, door validity, exit distances."""

from collections import deque
import heapq
import math
from shapely.geometry import box as shapely_box


def _room_to_box(room: dict):
    return shapely_box(room["x"], room["y"], room["x"] + room["w"], room["y"] + room["h"])


def _room_centroid(room: dict) -> tuple[float, float]:
    return (room["x"] + room["w"] / 2.0, room["y"] + room["h"] / 2.0)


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


def shortest_hop_distances(graph: dict[str, set[str]], start_nodes: list[str]) -> dict[str, int]:
    """Return shortest-hop BFS distances from start_nodes to all reachable nodes."""
    dist: dict[str, int] = {}
    queue: deque[str] = deque()
    for s in start_nodes:
        if s in graph and s not in dist:
            dist[s] = 0
            queue.append(s)
    while queue:
        node = queue.popleft()
        for neighbor in graph.get(node, set()):
            if neighbor not in dist:
                dist[neighbor] = dist[node] + 1
                queue.append(neighbor)
    return dist


def exterior_door_rooms(plan: dict) -> list[dict]:
    """Return list of room dicts that have a direct door to 'outside'."""
    room_map = {r["id"]: r for r in plan.get("rooms", [])}
    exit_ids: list[str] = []
    for door in plan.get("doors", []):
        a, b = door["a"], door["b"]
        if a == "outside" and b in room_map and b not in exit_ids:
            exit_ids.append(b)
        elif b == "outside" and a in room_map and a not in exit_ids:
            exit_ids.append(a)
    return [room_map[rid] for rid in exit_ids]


def walking_distances_to_exits(plan: dict) -> dict[str, float]:
    """Compute shortest walking-path distance on the door graph to nearest exterior exit.

    Uses Euclidean distance between connected room centroids along door edges.
    """
    rooms = plan.get("rooms", [])
    room_map = {r["id"]: r for r in rooms}
    centroids = {r["id"]: _room_centroid(r) for r in rooms}
    graph = build_door_graph(plan, include_outside=False)
    exits = exterior_door_rooms(plan)

    dist: dict[str, float] = {}
    pq: list[tuple[float, str]] = []
    for ex in exits:
        rid = ex["id"]
        dist[rid] = 0.0
        heapq.heappush(pq, (0.0, rid))

    while pq:
        d, node = heapq.heappop(pq)
        if d > dist.get(node, float("inf")):
            continue
        cx1, cy1 = centroids[node]
        for nb in graph.get(node, set()):
            if nb not in room_map:
                continue
            cx2, cy2 = centroids[nb]
            step = math.hypot(cx2 - cx1, cy2 - cy1)
            nd = d + step
            if nd < dist.get(nb, float("inf")):
                dist[nb] = nd
                heapq.heappush(pq, (nd, nb))

    return dist


def min_exit_spacing(plan: dict) -> float | None:
    """Return minimum centroid distance between distinct exterior-door rooms, or None if <2 exits."""
    exits = exterior_door_rooms(plan)
    if len(exits) < 2:
        return None
    centroids = [_room_centroid(r) for r in exits]
    best = float("inf")
    for i in range(len(centroids)):
        for j in range(i + 1, len(centroids)):
            d = math.hypot(centroids[i][0] - centroids[j][0], centroids[i][1] - centroids[j][1])
            best = min(best, d)
    return best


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
