"""Direction-type icon captcha solver (MD5 arrow lookup + 8-class YOLO + log-p assignment)."""

from __future__ import annotations

import ast
import functools
import hashlib
from typing import TypedDict

import numpy as np

from ._common import (
    UnsupportedModelError,
    UnsupportedQuestionError,
    YoloSession,
    assign_one_to_one,
    box_center,
    decode_image,
    load_yolo_session,
    run_yolo,
)
from ._config import CONF_THRES, DIR_HASHES, DIR_NAMES, IOU_THRES, MAX_DET
from .hub import get_model_path


class Detection(TypedDict):
    direction: str
    bbox: list[int]
    conf: float


@functools.lru_cache(maxsize=1)
def _yolo_session() -> YoloSession:
    return load_yolo_session(get_model_path(), default_box_fmt='cxcywh')


@functools.lru_cache(maxsize=1)
def _dir_names() -> tuple[str, ...]:
    """Direction names in channel order; model metadata first, ``DIR_NAMES`` last."""
    raw = _yolo_session().meta.get('names')
    if raw is None:
        names = tuple(DIR_NAMES)
    else:
        parsed = ast.literal_eval(raw)  # ultralytics writes "{0: 'u', 1: 'd', ...}"
        names = tuple(parsed[i] for i in sorted(parsed))

    known = sorted(DIR_HASHES.values())
    if sorted(names) != known:
        raise UnsupportedModelError(f'model classes {sorted(names)} != {known}')
    return names


def _detect_with_probs(
    bg: np.ndarray, max_det: int = MAX_DET
) -> tuple[list[Detection], np.ndarray, tuple[str, ...]]:
    """Detect up to ``max_det`` icons and return ``(detections, probs, names)``."""
    names = _dir_names()
    boxes, confs, cls_ids, probs = run_yolo(
        _yolo_session(),
        bg,
        conf_thres=CONF_THRES,
        iou_thres=IOU_THRES,
        max_det=max_det,
        expected_nc=len(names),
    )
    detections: list[Detection] = [
        {
            'direction': names[int(c)],
            'bbox': b.tolist(),
            'conf': float(p),
        }
        for c, p, b in zip(cls_ids, confs, boxes, strict=True)
    ]
    return detections, probs, names


def _detect(bg: np.ndarray, max_det: int = MAX_DET) -> list[Detection]:
    """Detect up to ``max_det`` direction icons in ``bg``."""
    detections, _, _ = _detect_with_probs(bg, max_det=max_det)
    return detections


def _match_direction(
    direction: str,
    detections: list[Detection],
    used: set[int],
    h: int,
    w: int,
) -> tuple[float, float] | None:
    chosen = next(
        (
            i
            for i in range(len(detections))
            if i not in used and detections[i]['direction'] == direction
        ),
        None,
    )
    if chosen is None:
        return None
    used.add(chosen)
    return box_center(detections[chosen]['bbox'], h, w)


def solve_direction(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]:
    """Locate each direction-type question icon inside ``imgs`` via log-p assignment."""
    target_dirs: list[str] = []
    for ques_img in ques:
        q_hash = hashlib.md5(ques_img).hexdigest()
        direction = DIR_HASHES.get(q_hash)
        if direction is None:
            raise UnsupportedQuestionError(
                f'icon: question MD5 {q_hash!r} is not a known direction asset'
            )
        target_dirs.append(direction)

    bg = decode_image(imgs)
    if bg is None:
        raise ValueError('icon: failed to decode background image')
    if not target_dirs:
        return []

    h, w = bg.shape[:2]
    detections, probs, names = _detect_with_probs(bg)
    if len(detections) < len(target_dirs):
        raise UnsupportedQuestionError(
            f'icon: detected {len(detections)} boxes, expected at least {len(target_dirs)}'
        )

    dir_to_col = {name: i for i, name in enumerate(names)}
    col_indices = [dir_to_col[d] for d in target_dirs]
    score_matrix = np.log(np.clip(probs[:, col_indices].T, 1e-6, 1.0))
    matched_indices = assign_one_to_one(score_matrix)
    return [box_center(detections[i]['bbox'], h, w) for i in matched_indices]
