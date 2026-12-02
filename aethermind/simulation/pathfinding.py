import heapq
from typing import Dict, List, Set, Tuple

GRID_SIZE = 20

# Major arterial roads on rows 5, 10, 15 and columns 5, 10, 15
ROAD_ROWS = {5, 10, 15}
ROAD_COLS = {5, 10, 15}

TRAFFIC_SIGNALS: List[Tuple[int, int]] = [
    (r, c) for r in ROAD_ROWS for c in ROAD_COLS
]


def is_road(x: int, y: int) -> bool:
    return x in ROAD_COLS or y in ROAD_ROWS


def get_signal_state(tick: int, x: int, y: int) -> str:
    if (y, x) in TRAFFIC_SIGNALS:
        return "GREEN_NS" if (tick // 2) % 2 == 0 else "GREEN_EW"
    return "NONE"


def astar_next_step(start: Tuple[int, int], goal: Tuple[int, int]) -> Tuple[int, int]:
    if start == goal:
        return start

    def heuristic(a: Tuple[int, int], b: Tuple[int, int]) -> float:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    frontier: List[Tuple[float, Tuple[int, int]]] = [(0.0, start)]
    came_from: Dict[Tuple[int, int], Tuple[int, int] | None] = {start: None}
    cost_so_far: Dict[Tuple[int, int], float] = {start: 0.0}

    while frontier:
        _, current = heapq.heappop(frontier)
        if current == goal:
            break

        cx, cy = current
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                # Prefer roads (cost 1.0) over off-road (cost 2.2)
                step_cost = 1.0 if is_road(nx, ny) else 2.2
                new_cost = cost_so_far[current] + step_cost
                nxt = (nx, ny)
                if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                    cost_so_far[nxt] = new_cost
                    priority = new_cost + heuristic(nxt, goal)
                    heapq.heappush(frontier, (priority, nxt))
                    came_from[nxt] = current

    if goal not in came_from:
        return start

    curr = goal
    while came_from[curr] is not None and came_from[curr] != start:
        curr = came_from[curr]  # type: ignore[assignment]
    return curr
