"""Similarity-based icon captcha solver: YOLO box detector + Siamese matching."""

from __future__ import annotations

import ast
import functools
import itertools
import math
from collections.abc import Sequence

import cv2
import numpy as np
import onnxruntime as ort

from ._common import (
    UnsupportedModelError,
    UnsupportedQuestionError,
    decode_image,
    letterbox_blob,
    letterbox_params,
    nms_boxes,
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


def _static_dim(dim: object, fallback: int) -> int:
    return dim if isinstance(dim, int) and dim > 0 else fallback


@functools.lru_cache(maxsize=1)
def _locate_session() -> tuple[ort.InferenceSession, str, tuple[int, int], str]:
    session = ort.InferenceSession(
        str(get_locate_model_path()), providers=['CPUExecutionProvider']
    )
    meta = session.get_modelmeta().custom_metadata_map
    if (meta.get('end2end') or 'False').strip().lower() == 'true':
        raise UnsupportedModelError('locate model has built-in NMS (end2end=True)')

    inp = session.get_inputs()[0]
    in_h = _static_dim(inp.shape[2], 320)
    in_w = _static_dim(inp.shape[3], 320)
    box_fmt = (meta.get('box_format') or '').strip().lower()
    if box_fmt not in ('xyxy', 'cxcywh'):
        box_fmt = 'xyxy'
    return session, inp.name, (in_h, in_w), box_fmt


@functools.lru_cache(maxsize=1)
def _siamese_session() -> tuple[ort.InferenceSession, str, int, np.ndarray, np.ndarray]:
    session = ort.InferenceSession(
        str(get_siamese_model_path()), providers=['CPUExecutionProvider']
    )
    meta = session.get_modelmeta().custom_metadata_map
    inp = session.get_inputs()[0]
    img_size = int(meta.get('img_size', _static_dim(inp.shape[2], SIM_DEFAULT_SIZE)))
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
    session, inp_name, shape, box_fmt = _locate_session()
    h, w = bg.shape[:2]
    blob = letterbox_blob(bg, shape)
    raw = np.asarray(session.run(None, {inp_name: blob})[0])[0]

    rows = raw.T if raw.shape[0] < raw.shape[1] else raw
    if rows.shape[1] < 5:
        raise UnsupportedModelError(
            f'locate output shape {rows.shape} expected (anchors, 4 + nc)'
        )

    scores = rows[:, 4:].max(axis=1)
    mask = scores >= conf
    rows, scores = rows[mask], scores[mask]
    if len(rows) == 0:
        return []

    a, b, c, d = rows[:, :4].T
    if box_fmt == 'cxcywh':
        x1, y1, x2, y2 = a - c / 2, b - d / 2, a + c / 2, b + d / 2
    else:
        x1, y1, x2, y2 = a, b, c, d

    r, _, _, pad_w, pad_h = letterbox_params((h, w), shape)
    boxes = np.stack(
        (
            np.clip((x1 - pad_w) / r, 0, w),
            np.clip((y1 - pad_h) / r, 0, h),
            np.clip((x2 - pad_w) / r, 0, w),
            np.clip((y2 - pad_h) / r, 0, h),
        ),
        axis=1,
    )
    keep = nms_boxes(boxes, scores, iou)[:max_det]

    result: list[list[int]] = []
    for idx in keep:
        xa, ya, xb, yb = (round(float(v)) for v in boxes[idx])
        if xb > xa and yb > ya:
            result.append([xa, ya, xb, yb])
    return result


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


def _assign(sim: np.ndarray) -> list[int]:
    """One-to-one assignment maximizing total cosine similarity."""
    n, m = sim.shape
    if n > m:
        raise UnsupportedQuestionError(
            f'icon: {n} questions but only {m} background detections'
        )
    if math.perm(m, n) <= 20_000:
        perms = np.array(list(itertools.permutations(range(m), n)))
        return perms[np.argmax(sim[np.arange(n), perms].sum(axis=1))].tolist()

    # Fallback greedy assignment if candidate pool is unexpectedly large.
    chosen: list[int] = [-1] * n
    used_rows: set[int] = set()
    used_cols: set[int] = set()
    flat_order = np.argsort(-sim, axis=None)
    for flat_idx in flat_order:
        r, c = divmod(int(flat_idx), m)
        if r not in used_rows and c not in used_cols:
            chosen[r] = c
            used_rows.add(r)
            used_cols.add(c)
            if len(used_rows) == n:
                break
    return chosen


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

    return [
        (
            min(1.0, max(0.0, (boxes[i][0] + boxes[i][2]) / (2.0 * w))),
            min(1.0, max(0.0, (boxes[i][1] + boxes[i][3]) / (2.0 * h))),
        )
        for i in matched_idx
    ]
