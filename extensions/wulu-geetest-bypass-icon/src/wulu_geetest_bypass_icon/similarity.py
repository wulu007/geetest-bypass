"""Similarity-based icon captcha solver: YOLO box detector + Siamese matching."""

from __future__ import annotations

import ast
import functools
from collections.abc import Sequence

import cv2
import numpy as np
import onnxruntime as ort

from ._common import (
    UnsupportedQuestionError,
    YoloSession,
    assign_one_to_one,
    box_center,
    decode_image,
    load_yolo_session,
    run_yolo,
    static_dim,
    to_bgr_white,
)
from ._config import (
    SIM_ANGLES,
    SIM_CONF_THRES,
    SIM_DEFAULT_MEAN,
    SIM_DEFAULT_SIZE,
    SIM_DEFAULT_STD,
    SIM_IOU_THRES,
    SIM_MAX_DET,
)
from .hub import get_locate_model_path, get_siamese_model_path


@functools.lru_cache(maxsize=1)
def _locate_session() -> YoloSession:
    return load_yolo_session(get_locate_model_path(), default_box_fmt='xyxy')


@functools.lru_cache(maxsize=1)
def _siamese_session() -> tuple[ort.InferenceSession, str, int, np.ndarray, np.ndarray]:
    session = ort.InferenceSession(
        str(get_siamese_model_path()), providers=['CPUExecutionProvider']
    )
    meta = session.get_modelmeta().custom_metadata_map
    inp = session.get_inputs()[0]
    img_size = int(meta.get('img_size', static_dim(inp.shape[2], SIM_DEFAULT_SIZE)))
    mean_vals = ast.literal_eval(meta['mean']) if 'mean' in meta else SIM_DEFAULT_MEAN
    std_vals = ast.literal_eval(meta['std']) if 'std' in meta else SIM_DEFAULT_STD
    mean = np.asarray(mean_vals, dtype=np.float32).reshape(3, 1, 1)
    std = np.asarray(std_vals, dtype=np.float32).reshape(3, 1, 1)
    return session, inp.name, img_size, mean, std


def detect_similarity_boxes(
    bg: np.ndarray,
    *,
    conf: float = SIM_CONF_THRES,
    iou: float = SIM_IOU_THRES,
    max_det: int = SIM_MAX_DET,
) -> list[list[int]]:
    """Detect icon bounding boxes ``[x1, y1, x2, y2]`` in pixel coordinates."""
    boxes, _, _, _ = run_yolo(
        _locate_session(), bg, conf_thres=conf, iou_thres=iou, max_det=max_det
    )
    return [
        [int(xa), int(ya), int(xb), int(yb)]
        for xa, ya, xb, yb in boxes
        if xb > xa and yb > ya
    ]


def _to_rgb_white(src: bytes | np.ndarray) -> np.ndarray:
    img = decode_image(src) if isinstance(src, bytes) else src
    if img is None:
        raise ValueError('icon: failed to decode image bytes')
    return to_bgr_white(img)[..., ::-1].copy()


def _prep_rgb(
    rgb: np.ndarray, size: int, mean: np.ndarray, std: np.ndarray
) -> np.ndarray:
    resized = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_LINEAR)
    chw = resized.transpose(2, 0, 1).astype(np.float32) / 255.0
    return (chw - mean) / std


def _rotated_prompts(
    rgb: np.ndarray,
    size: int,
    angles: Sequence[float],
    mean: np.ndarray,
    std: np.ndarray,
) -> list[np.ndarray]:
    resized = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_LINEAR)
    center = ((size - 1) / 2.0, (size - 1) / 2.0)
    variants: list[np.ndarray] = []
    for ang in angles:
        if ang == 0.0:
            im = resized
        else:
            mat = cv2.getRotationMatrix2D(center, ang, 1.0)
            im = cv2.warpAffine(
                resized,
                mat,
                (size, size),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(255, 255, 255),
            )
        chw = im.transpose(2, 0, 1).astype(np.float32) / 255.0
        variants.append((chw - mean) / std)
    return variants


_assign = assign_one_to_one


def match_similarity(
    ques: Sequence[bytes | np.ndarray],
    crops: Sequence[np.ndarray],
    *,
    angles: Sequence[float] = SIM_ANGLES,
) -> tuple[list[int], np.ndarray]:
    """Match each question icon to a distinct background crop; returns ``(indices, sim_matrix)``."""
    if not ques:
        raise UnsupportedQuestionError('icon: empty question list')
    if len(crops) < len(ques):
        raise UnsupportedQuestionError(
            f'icon: {len(ques)} questions but only {len(crops)} candidate crops'
        )

    session, inp_name, img_size, mean, std = _siamese_session()
    q_rgbs = [_to_rgb_white(q) for q in ques]
    c_rgbs = [_to_rgb_white(c) for c in crops]
    use_angles = tuple(angles) or (0.0,)

    q_blobs = [
        v for q in q_rgbs for v in _rotated_prompts(q, img_size, use_angles, mean, std)
    ]
    c_blobs = [_prep_rgb(c, img_size, mean, std) for c in c_rgbs]
    blob = np.stack([*q_blobs, *c_blobs]).astype(np.float32)

    embs = np.asarray(session.run(None, {inp_name: blob})[0])
    embs = embs / (np.linalg.norm(embs, axis=1, keepdims=True) + 1e-9)

    n = len(q_rgbs)
    split = n * len(use_angles)
    q_embs = embs[:split].reshape(n, len(use_angles), -1)
    c_embs = embs[split:]
    sim = np.einsum('nkd,md->knm', q_embs, c_embs).max(axis=0)  # (n, m)
    return _assign(sim), sim


def solve_similarity(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]:
    """Locate candidate icons in ``imgs`` and match ``ques`` via Siamese embeddings."""
    bg = decode_image(imgs)
    if bg is None:
        raise ValueError('icon: failed to decode background image')

    h, w = bg.shape[:2]
    boxes = detect_similarity_boxes(bg)
    if len(boxes) < len(ques):
        raise UnsupportedQuestionError(
            f'icon: detected {len(boxes)} boxes, expected at least {len(ques)}'
        )

    crops = [bg[y1:y2, x1:x2] for x1, y1, x2, y2 in boxes]
    matched_idx, _ = match_similarity(ques, crops)

    return [box_center(boxes[i], h, w) for i in matched_idx]
