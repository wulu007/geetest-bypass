from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, NamedTuple


class CanvasPoint(NamedTuple):
    """Normalized ``(x, y, t)`` point for canvas ``userresponse``."""

    x: float
    y: float
    t: int = 0


@dataclass(frozen=True, slots=True)
class CanvasAction:
    """Unified output action for all Geetest v4 ``canvas`` challenges."""

    kind: Literal['tap', 'drag']
    points: tuple[CanvasPoint, ...]

    @property
    def passtime(self) -> int:
        return self.points[-1].t if self.points else 0

    def to_userresponse(self) -> dict[str, Any]:
        if not self.points:
            raise ValueError('canvas action has no points')
        if self.kind == 'tap':
            return {'kind': 'tap', 'point': list(self.points[0])}
        return {
            'kind': 'drag',
            'start': list(self.points[0]),
            'end': list(self.points[-1]),
            'path': [list(p) for p in self.points],
        }
