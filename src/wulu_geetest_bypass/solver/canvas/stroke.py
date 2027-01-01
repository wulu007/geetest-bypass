from __future__ import annotations

import math

from ._geom import layer_centroid
from ._types import CanvasAction, CanvasPoint
from ...parser.scene import ScenePacket


def _extract_anchor_centers(sc: ScenePacket) -> list[tuple[float, float]]:
    """Extract distinct static target centers from ``below`` layers."""
    candidates: list[tuple[int, tuple[float, float]]] = []
    for layer in sc.below:
        vcount = sum(len(poly) for poly in layer.points)
        if not vcount:
            continue
        center = layer_centroid(layer)
        replaced = False
        for idx, (prev_len, prev_center) in enumerate(candidates):
            if (
                math.hypot(center[0] - prev_center[0], center[1] - prev_center[1])
                < 15.0
            ):
                if vcount < prev_len:
                    candidates[idx] = (vcount, center)
                replaced = True
                break
        if not replaced:
            candidates.append((vcount, center))
    return [c for _, c in candidates]


def _merge_stops(
    pts: list[tuple[float, float]], min_dist: float = 2.0
) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for pt in pts:
        if not out or math.hypot(pt[0] - out[-1][0], pt[1] - out[-1][1]) >= min_dist:
            out.append(pt)
    return out


def _stationary_stops(
    pts: list[tuple[float, float]], min_frames: int = 5, max_step: float = 0.5
) -> list[tuple[float, float]]:
    stops: list[tuple[float, float]] = []
    run: list[tuple[float, float]] = []
    for pt in pts:
        if not run or math.hypot(pt[0] - run[-1][0], pt[1] - run[-1][1]) <= max_step:
            run.append(pt)
        else:
            if len(run) >= min_frames:
                stops.append(
                    (
                        sum(x for x, _ in run) / len(run),
                        sum(y for _, y in run) / len(run),
                    )
                )
            run = [pt]
    if len(run) >= min_frames:
        stops.append(
            (sum(x for x, _ in run) / len(run), sum(y for _, y in run) / len(run))
        )
    return _merge_stops(stops, min_dist=5.0)


def find_stroke_stops(sc: ScenePacket) -> CanvasAction | None:
    """Extract ordered normalized waypoints for a tape+stroke scene."""
    active_seqs = [
        seq
        for item in sc.tape_items
        if (seq := [(x, y) for _, x, y in item.active_positions()])
    ]
    if not active_seqs:
        return None

    max_active = max(len(seq) for seq in active_seqs)
    stops: list[tuple[float, float]] = []

    for seq in active_seqs:
        if 0 < len(seq) < max_active:
            merged = _merge_stops(seq)
            if len(merged) > len(stops):
                stops = merged

    if len(stops) < 2:
        main_seq = next(seq for seq in active_seqs if len(seq) == max_active)
        stops = _stationary_stops(main_seq)

    anchors = _extract_anchor_centers(sc)
    if anchors:
        snapped: list[tuple[float, float]] = []
        for pt in stops:
            nearest = min(anchors, key=lambda a: math.hypot(pt[0] - a[0], pt[1] - a[1]))
            if math.hypot(pt[0] - nearest[0], pt[1] - nearest[1]) < 25.0:
                snapped.append(nearest)
            else:
                snapped.append(pt)
        stops = _merge_stops(snapped)

    if len(stops) < 2:
        return None
    return CanvasAction(
        kind='drag',
        points=tuple(
            CanvasPoint(round(x / sc.w, 4), round(y / sc.h, 4)) for x, y in stops
        ),
    )
