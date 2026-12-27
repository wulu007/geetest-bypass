"""Entry point for the ``icon`` captcha solver (dispatches direction & similarity)."""

from __future__ import annotations

from typing import Literal

from ._common import UnsupportedQuestionError
from .direction import Detection, _detect, _match_direction, solve_direction
from .similarity import solve_similarity

IconType = Literal['direction', 'similarity']

__all__ = [
    'Detection',
    'IconType',
    '_detect',
    '_match_direction',
    'solve_icon',
]


def solve_icon(
    imgs: bytes,
    ques: list[bytes],
    icon_type: IconType = 'direction',
) -> list[tuple[float, float]]:
    """Locate each question icon inside the background image.

    - ``icon_type='direction'`` (default): MD5 arrow lookup paired with the
      8-class direction YOLO detector and global log-probability assignment.
    - ``icon_type='similarity'``: single-class box detector paired with
      rotation-TTA Siamese embedding matching.
    """
    if icon_type == 'similarity':
        return solve_similarity(imgs, ques)
    if icon_type != 'direction':
        raise UnsupportedQuestionError(f'icon: unsupported icon_type {icon_type!r}')
    return solve_direction(imgs, ques)
