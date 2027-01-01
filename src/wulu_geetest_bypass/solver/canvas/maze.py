from __future__ import annotations

import heapq
import math
from collections import deque

from ._geom import layer_bbox, layer_centroid, point_in_layer
from ._types import CanvasAction, CanvasPoint
from ...parser.scene import DragTarget, ScenePacket, ShapeLayer

Cell = tuple[int, int]
Point = tuple[float, float]

STEP = 4
WALL_PENALTY = 12.0
DIRS = tuple(
    (dx, dy, math.hypot(dx, dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy
)


def _bbox_area(layer: ShapeLayer) -> float:
    x0, y0, x1, y1 = layer_bbox(layer)
    return (x1 - x0) * (y1 - y0)


def _find_goal_and_corridor(
    sc: ScenePacket, start: Point
) -> tuple[Point, ShapeLayer] | None:
    """Locate the goal center and innermost corridor covering both start and goal."""
    max_goal_area = 0.25 * sc.w * sc.h
    goal: Point | None = None
    for layer in reversed(sc.below):
        if layer.points and _bbox_area(layer) <= max_goal_area:
            center = layer_centroid(layer)
            if math.dist(center, start) > 15.0:
                goal = center
                break
    if goal is None:
        return None

    corridors = [
        layer
        for layer in sc.below
        if layer.points
        and point_in_layer(start[0], start[1], layer)
        and point_in_layer(goal[0], goal[1], layer)
    ]
    if not corridors:
        return None
    return goal, min(corridors, key=_bbox_area)


def _rasterize_corridor(
    corridor: ShapeLayer, gw: int, gh: int, step: int = STEP
) -> list[list[bool]]:
    """Scanline-fill each corridor sub-polygon onto a ``gw x gh`` walkability grid."""
    half = step / 2
    walk = [[False] * gw for _ in range(gh)]
    for poly in corridor.points:
        if len(poly) < 3:
            continue
        pts_px = [(p[0] / 10, p[1] / 10) for p in poly]
        gy0 = max(0, int(min(y for _, y in pts_px) // step))
        gy1 = min(gh - 1, int(max(y for _, y in pts_px) // step))
        m = len(pts_px)
        for gy in range(gy0, gy1 + 1):
            py = gy * step + half
            xs: list[float] = []
            xj, yj = pts_px[-1]
            for i in range(m):
                xi, yi = pts_px[i]
                if (yi > py) != (yj > py):
                    xs.append(xi + (py - yi) * (xj - xi) / (yj - yi))
                xj, yj = xi, yi
            xs.sort()
            row = walk[gy]
            for k in range(0, len(xs) - 1, 2):
                gx0 = max(0, math.ceil((xs[k] - half) / step))
                gx1 = min(gw - 1, math.floor((xs[k + 1] - half) / step))
                if gx0 <= gx1:
                    row[gx0 : gx1 + 1] = [True] * (gx1 - gx0 + 1)
    return walk


def _wall_distances(walk: list[list[bool]], gw: int, gh: int) -> list[list[int]]:
    """Multi-source BFS computing grid distance from each cell to the nearest wall."""
    dist = [[-1] * gw for _ in range(gh)]
    q: deque[Cell] = deque()
    for gy in range(gh):
        row_w = walk[gy]
        row_d = dist[gy]
        for gx in range(gw):
            if not row_w[gx]:
                row_d[gx] = 0
                q.append((gx, gy))
    while q:
        x, y = q.popleft()
        d = dist[y][x] + 1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < gw and 0 <= ny < gh and dist[ny][nx] < 0:
                dist[ny][nx] = d
                q.append((nx, ny))
    return dist


def _astar_centered(
    walk: list[list[bool]],
    dist: list[list[int]],
    start: Cell,
    goal: Cell,
    gw: int,
    gh: int,
) -> list[Cell] | None:
    """A* pathfinding preferring cells further from corridor walls."""
    sx, sy = start
    ex, ey = goal
    inf = float('inf')
    best = [[inf] * gw for _ in range(gh)]
    parent: list[list[Cell | None]] = [[None] * gw for _ in range(gh)]
    best[sy][sx] = 0.0
    pq: list[tuple[float, float, int, int]] = [
        (math.hypot(ex - sx, ey - sy), 0.0, sx, sy)
    ]

    while pq:
        _, cost, x, y = heapq.heappop(pq)
        if x == ex and y == ey:
            path: list[Cell] = []
            cur: Cell | None = goal
            while cur is not None:
                path.append(cur)
                cur = parent[cur[1]][cur[0]]
            return path[::-1]
        if cost > best[y][x]:
            continue

        row_y = walk[y]
        for dx, dy, move_cost in DIRS:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < gw and 0 <= ny < gh and walk[ny][nx]):
                continue
            if dx and dy and not (row_y[nx] and walk[ny][x]):
                continue
            clearance = max(dist[ny][nx], 0)
            ncost = cost + move_cost * (1.0 + WALL_PENALTY / (clearance + 0.5))
            if ncost < best[ny][nx]:
                best[ny][nx] = ncost
                parent[ny][nx] = (x, y)
                heapq.heappush(
                    pq, (ncost + math.hypot(ex - nx, ey - ny), ncost, nx, ny)
                )
    return None


def _simplify_path(
    pts: list[Point], min_step: float = 8.0, angle_tol: float = 0.08
) -> list[Point]:
    """Drop overly dense points and merge nearly collinear waypoints."""
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for pt in pts[1:-1]:
        if math.dist(pt, out[-1]) < min_step:
            continue
        if len(out) >= 2:
            v1x, v1y = out[-1][0] - out[-2][0], out[-1][1] - out[-2][1]
            v2x, v2y = pt[0] - out[-1][0], pt[1] - out[-1][1]
            turn = abs(math.atan2(v1x * v2y - v1y * v2x, v1x * v2x + v1y * v2y))
            if turn < angle_tol:
                out[-1] = pt
                continue
        out.append(pt)
    out.append(pts[-1])
    return out


def find_maze_path(sc: ScenePacket) -> CanvasAction | None:
    """Find a wall-centered drag path through a static maze corridor."""
    target = sc.interaction.get('target')
    if not isinstance(target, DragTarget) or not sc.below:
        return None

    start = target.origin
    found = _find_goal_and_corridor(sc, start)
    if found is None:
        return None
    goal, corridor = found

    half = STEP / 2
    gw, gh = sc.w // STEP, sc.h // STEP
    if gw <= 0 or gh <= 0:
        return None

    walk = _rasterize_corridor(corridor, gw, gh)

    def to_cell(p: Point) -> Cell:
        return (
            max(0, min(gw - 1, int(p[0] // STEP))),
            max(0, min(gh - 1, int(p[1] // STEP))),
        )

    start_cell, goal_cell = to_cell(start), to_cell(goal)
    walk[start_cell[1]][start_cell[0]] = True
    walk[goal_cell[1]][goal_cell[0]] = True

    dist = _wall_distances(walk, gw, gh)
    cells = _astar_centered(walk, dist, start_cell, goal_cell, gw, gh)
    if not cells:
        return None

    raw_pts = [start, *((x * STEP + half, y * STEP + half) for x, y in cells), goal]
    pts = _simplify_path(raw_pts)
    return CanvasAction(
        kind='drag',
        points=tuple(
            CanvasPoint(round(x / sc.w, 4), round(y / sc.h, 4)) for x, y in pts
        ),
    )
