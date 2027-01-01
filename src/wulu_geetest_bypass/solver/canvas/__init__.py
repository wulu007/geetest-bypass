from __future__ import annotations

from collections.abc import Callable

from ._types import CanvasAction, CanvasPoint
from .cup import find_ball_cup
from .maze import find_maze_path
from .stroke import find_stroke_stops
from ...parser.scene import ScenePacket, decode_scene

_CanvasRoute = tuple[str, str | None, str | None]
_SOLVERS: dict[_CanvasRoute, Callable[[ScenePacket], CanvasAction | None]] = {
    ('tape', 'tap', None): find_ball_cup,
    ('tape', 'drag', 'stroke'): find_stroke_stops,
    ('static', 'drag', None): find_maze_path,
}


def solve_canvas(question: ScenePacket | str) -> CanvasAction:
    """Solve a Geetest v4 ``canvas`` challenge into a :class:`CanvasAction`."""
    sc = decode_scene(question) if isinstance(question, str) else question
    route: _CanvasRoute = (
        sc.render_mode,
        sc.interaction.get('mode'),
        (sc.control or {}).get('kind'),
    )
    if (solver := _SOLVERS.get(route)) and (action := solver(sc)):
        return action

    raise ValueError(f'unsupported or unsolvable canvas scene {route}')


__all__ = [
    'CanvasAction',
    'CanvasPoint',
    'find_ball_cup',
    'find_maze_path',
    'find_stroke_stops',
    'solve_canvas',
]
