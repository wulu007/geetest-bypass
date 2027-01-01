from __future__ import annotations

import math

from ._geom import transform_centroid
from ._types import CanvasAction, CanvasPoint
from ...parser.scene import ScenePacket, TapeItem


def find_ball_cup(sc: ScenePacket) -> CanvasAction | None:
    """Locate the final cup covering the hidden ball by frame-by-frame tracking."""
    ball_last: tuple[int, float, float] | None = None
    cups: list[TapeItem] = []

    for item in sc.tape_items:
        if not item.base:
            continue
        nz = item.active_positions()
        if not nz:
            continue
        if len(nz) < len(item.frames):
            ball_last = nz[-1]
        else:
            cups.append(item)

    if ball_last is None or not cups:
        return None

    f_hide, bx, _ = ball_last
    frame_count = len(cups[0].frames)

    def _cup_pos(cup: TapeItem, f: int) -> tuple[float, float]:
        fr = cup.frames[f]
        return fr[4] / 10, fr[5] / 10

    cur_cup = min(cups, key=lambda c: abs(_cup_pos(c, f_hide)[0] - bx))
    cur_x, cur_y = _cup_pos(cur_cup, f_hide)
    for f in range(f_hide + 1, frame_count):
        cur_cup = min(
            cups,
            key=lambda c: math.hypot(
                _cup_pos(c, f)[0] - cur_x, _cup_pos(c, f)[1] - cur_y
            ),
        )
        cur_x, cur_y = _cup_pos(cur_cup, f)

    assert cur_cup.base is not None
    cx, cy = transform_centroid(cur_cup.base, cur_cup.frames[-1])
    return CanvasAction(
        kind='tap',
        points=(CanvasPoint(round(cx / sc.w, 4), round(cy / sc.h, 4)),),
    )
