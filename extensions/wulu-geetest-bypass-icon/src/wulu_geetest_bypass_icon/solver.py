from __future__ import annotations

import ast
import functools
import hashlib
from typing import Literal, TypedDict

import numpy as np

from ._common import (
    UnsupportedModelError,
    UnsupportedQuestionError,
    decode_image,
    letterbox_blob,
    letterbox_params,
    nms_boxes,
)
from ._config import (
    CONF_THRES,
    DIR_HASHES,
    DIR_NAMES,
    IOU_THRES,
    MAX_DET,
)
from .hub import get_model_path
from .similarity import solve_similarity

IconType = Literal['direction', 'similarity']


class Detection(TypedDict):
    direction: str
    bbox: list[int]
    conf: float


def solve_icon(
    imgs: bytes,
    ques: list[bytes],
    icon_type: IconType = 'direction',
) -> list[tuple[float, float]]:
    """Locate each question icon inside the background image.

    - ``icon_type='direction'`` (default): MD5 arrow lookup (``DIR_HASHES``)
      paired with the 8-class direction YOLO detector.
    - ``icon_type='similarity'``: single-class box detector paired with
      rotation-TTA Siamese embedding matching.
    """
    if icon_type == 'similarity':
        return solve_similarity(imgs, ques)
    if icon_type != 'direction':
        raise UnsupportedQuestionError(f'icon: unsupported icon_type {icon_type!r}')

    bg = decode_image(imgs)
    if bg is None:
        raise ValueError('icon: failed to decode background image')

    h, w = bg.shape[:2]
    detections = _detect(bg)

    used: set[int] = set()
    clicks: list[tuple[float, float]] = []
    for ques_img in ques:
        q_hash = hashlib.md5(ques_img).hexdigest()
        direction = DIR_HASHES.get(q_hash)
        if direction is None:
            raise UnsupportedQuestionError(
                f'icon: question MD5 {q_hash!r} is not a known direction asset'
            )

        center = _match_direction(direction, detections, used, h, w)
        if center is None:
            raise UnsupportedQuestionError(
                f'icon: no background detection for direction {direction!r}'
            )
        clicks.append(center)

    return clicks


def _match_direction(
    direction: str,
    detections: list[Detection],
    used: set[int],
    h: int,
    w: int,
) -> tuple[float, float] | None:
    unused = [i for i in range(len(detections)) if i not in used]
    # 只找严格相等的，找不到直接返回 None（触发报错）
    chosen = next((i for i in unused if detections[i]['direction'] == direction), None)
    if chosen is None:
        return None

    x1, y1, x2, y2 = detections[chosen]['bbox']
    used.add(chosen)
    return (
        min(1.0, max(0.0, (x1 + (x2 - x1) / 2.0) / w)),
        min(1.0, max(0.0, (y1 + (y2 - y1) / 2.0) / h)),
    )


@functools.lru_cache(maxsize=1)
def _maybe_session():
    model_path = get_model_path()
    import onnxruntime as ort

    return ort.InferenceSession(str(model_path), providers=['CPUExecutionProvider'])


@functools.lru_cache(maxsize=1)
def _dir_names() -> tuple[str, ...]:
    """Direction names in channel order; model metadata first, ``DIR_NAMES`` last."""
    meta = _maybe_session().get_modelmeta().custom_metadata_map
    if meta.get('end2end') == 'True':
        raise UnsupportedModelError('model has built-in NMS (end2end=True)')

    raw = meta.get('names')
    if raw is None:
        names = tuple(DIR_NAMES)
    else:
        parsed = ast.literal_eval(raw)  # ultralytics writes "{0: 'u', 1: 'd', ...}"
        names = tuple(parsed[i] for i in sorted(parsed))

    known = sorted(DIR_HASHES.values())
    if sorted(names) != known:
        raise UnsupportedModelError(f'model classes {sorted(names)} != {known}')
    return names


def _detect(bg: np.ndarray, max_det: int = MAX_DET) -> list[Detection]:
    """Detect up to ``max_det`` direction icons in ``bg``.

    Boxes are returned in background-image pixels, clipped to the image.
    """
    h, w = bg.shape[:2]
    names = _dir_names()
    boxes, confs, cls_ids = _predict(bg)
    keep = nms_boxes(boxes, confs, IOU_THRES)[:max_det]
    clipped = np.clip(boxes[keep], (0, 0, 0, 0), (w, h, w, h))

    return [
        {
            'direction': names[c],
            'bbox': b.astype(int).tolist(),
            'conf': float(p),
        }
        for c, p, b in zip(cls_ids[keep], confs[keep], clipped, strict=True)
    ]


def _predict(bg: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    session = _maybe_session()
    inp = session.get_inputs()[0]
    in_h, in_w = int(inp.shape[2]), int(inp.shape[3])
    nc = len(_dir_names())

    blob = letterbox_blob(bg, (in_h, in_w))
    raw = session.run([session.get_outputs()[0].name], {inp.name: blob})[0]
    # pyrefly: ignore [no-matching-overload]
    preds = np.squeeze(raw, axis=0).T  # (num_preds, 4 + nc)
    if preds.shape[1] != 4 + nc:
        raise UnsupportedModelError(
            f'model output has {preds.shape[1]} channels, expected {4 + nc}'
        )

    confs = preds[:, 4 : 4 + nc].max(axis=1)
    cls_ids = preds[:, 4 : 4 + nc].argmax(axis=1)

    # cxcywh → xyxy，反向 letterbox 还原到背景图坐标
    h0, w0 = bg.shape[:2]
    r, _, _, pad_w, pad_h = letterbox_params((h0, w0), (in_h, in_w))
    keep = confs >= CONF_THRES
    cx, cy, bw, bh = preds[keep, :4].T
    boxes = np.stack(
        (
            (cx - bw / 2 - pad_w) / r,
            (cy - bh / 2 - pad_h) / r,
            (cx + bw / 2 - pad_w) / r,
            (cy + bh / 2 - pad_h) / r,
        ),
        axis=1,
    )
    return boxes, confs[keep], cls_ids[keep]
