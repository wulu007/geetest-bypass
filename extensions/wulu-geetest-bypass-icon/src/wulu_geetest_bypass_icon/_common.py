"""Shared image decoding, box geometry, and exception types for icon solvers."""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import cv2
import numpy as np

if TYPE_CHECKING:
    import onnxruntime as ort


class UnsupportedQuestionError(NotImplementedError):
    """Raised when a question icon cannot be answered reliably."""


class UnsupportedModelError(RuntimeError):
    """Raised when the ONNX model does not match what the solver expects."""


def decode_image(data: bytes) -> np.ndarray | None:
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)


def to_bgr_white(img: np.ndarray) -> np.ndarray:
    """Ensure 3-channel BGR uint8, compositing alpha over white."""
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        alpha = img[:, :, 3:4].astype(np.float32) / 255.0
        bgr = img[:, :, :3].astype(np.float32)
        return np.clip(bgr * alpha + 255.0 * (1.0 - alpha), 0, 255).astype(np.uint8)
    return img[:, :, :3]


def letterbox_params(
    img_shape: tuple[int, int],
    target_shape: tuple[int, int],
) -> tuple[float, int, int, int, int]:
    h, w = img_shape
    in_h, in_w = target_shape
    r = min(in_w / w, in_h / h)
    new_w, new_h = round(w * r), round(h * r)
    pad_w = (in_w - new_w) // 2
    pad_h = (in_h - new_h) // 2
    return r, new_w, new_h, pad_w, pad_h


def letterbox_blob(img: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Letterbox ``img`` to ``shape`` (H, W) with 114 padding -> NCHW float32 RGB [0, 1]."""
    in_h, in_w = shape
    bgr = to_bgr_white(img)
    _, new_w, new_h, pad_w, pad_h = letterbox_params(bgr.shape[:2], shape)
    resized = cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((in_h, in_w, 3), 114, np.uint8)
    canvas[pad_h : pad_h + new_h, pad_w : pad_w + new_w] = resized
    blob = canvas[..., ::-1].transpose(2, 0, 1).astype(np.float32) / 255.0
    return np.ascontiguousarray(blob[None])


def resolve_box_format(meta: Mapping[str, str], *, default: str = 'xyxy') -> str:
    """Resolve box coordinate format (``'xyxy'`` or ``'cxcywh'``) from ONNX metadata."""
    fmt = (meta.get('box_format') or '').strip().lower()
    if fmt in ('xyxy', 'cxcywh'):
        return fmt
    if 'libreyolo_version' in meta:
        return 'xyxy'
    return default


def decode_boxes(
    coords: np.ndarray,
    img_shape: tuple[int, int],
    model_shape: tuple[int, int],
    box_fmt: str = 'xyxy',
) -> np.ndarray:
    """Convert raw ``(N, 4)`` boxes from model letterbox space to clipped pixels."""
    a, b, c, d = coords.T
    if box_fmt == 'cxcywh':
        x1, y1, x2, y2 = a - c / 2, b - d / 2, a + c / 2, b + d / 2
    else:
        x1, y1, x2, y2 = a, b, c, d

    h, w = img_shape
    r, _, _, pad_w, pad_h = letterbox_params((h, w), model_shape)
    return np.stack(
        (
            np.clip((x1 - pad_w) / r, 0, w),
            np.clip((y1 - pad_h) / r, 0, h),
            np.clip((x2 - pad_w) / r, 0, w),
            np.clip((y2 - pad_h) / r, 0, h),
        ),
        axis=1,
    )


def nms_boxes(boxes: np.ndarray, confs: np.ndarray, iou_thres: float) -> np.ndarray:
    x1, y1, x2, y2 = boxes.T
    areas = (x2 - x1) * (y2 - y1)
    order = np.argsort(-confs)
    keep: list[int] = []

    while order.size:
        i = int(order[0])
        keep.append(i)

        rest = order[1:]
        if rest.size == 0:
            break

        ix1 = np.maximum(x1[i], x1[rest])
        iy1 = np.maximum(y1[i], y1[rest])
        ix2 = np.minimum(x2[i], x2[rest])
        iy2 = np.minimum(y2[i], y2[rest])
        inter = np.maximum(0, ix2 - ix1) * np.maximum(0, iy2 - iy1)

        union = areas[i] + areas[rest] - inter
        iou = inter / (union + 1e-7)
        order = rest[iou <= iou_thres]

    return np.array(keep, dtype=np.int64)


def assign_one_to_one(score_matrix: np.ndarray) -> list[int]:
    """One-to-one row-to-column assignment maximizing total score."""
    n, m = score_matrix.shape
    if n > m:
        raise UnsupportedQuestionError(
            f'icon: {n} questions but only {m} background detections'
        )
    if n == 0:
        return []
    if math.perm(m, n) <= 20_000:
        perms = np.array(list(itertools.permutations(range(m), n)))
        return perms[np.argmax(score_matrix[np.arange(n), perms].sum(axis=1))].tolist()

    # Fallback greedy assignment if candidate pool is unexpectedly large.
    chosen: list[int] = [-1] * n
    used_rows: set[int] = set()
    used_cols: set[int] = set()
    flat_order = np.argsort(-score_matrix, axis=None)
    for flat_idx in flat_order:
        r, c = divmod(int(flat_idx), m)
        if r not in used_rows and c not in used_cols:
            chosen[r] = c
            used_rows.add(r)
            used_cols.add(c)
            if len(used_rows) == n:
                break
    return chosen


def box_center(bbox: Sequence[int], h: int, w: int) -> tuple[float, float]:
    """Return normalized ``(cx, cy)`` in ``[0, 1]`` for an ``xyxy`` pixel box."""
    x1, y1, x2, y2 = bbox
    return (
        min(1.0, max(0.0, (x1 + (x2 - x1) / 2.0) / w)),
        min(1.0, max(0.0, (y1 + (y2 - y1) / 2.0) / h)),
    )


@dataclass(frozen=True, slots=True)
class YoloSession:
    session: ort.InferenceSession
    input_name: str
    shape: tuple[int, int]
    box_fmt: str
    meta: Mapping[str, str]


def static_dim(dim: object, fallback: int) -> int:
    """Return ``dim`` as a positive int, or ``fallback`` for dynamic/symbolic axes."""
    return dim if isinstance(dim, int) and dim > 0 else fallback


def load_yolo_session(
    model_path: Path,
    *,
    default_box_fmt: str = 'xyxy',
    default_size: int = 320,
) -> YoloSession:
    """Load an ONNX YOLO detector and resolve its input shape and box format."""
    import onnxruntime as ort

    session = ort.InferenceSession(str(model_path), providers=['CPUExecutionProvider'])
    meta = session.get_modelmeta().custom_metadata_map
    if (meta.get('end2end') or 'False').strip().lower() == 'true':
        raise UnsupportedModelError('model has built-in NMS (end2end=True)')

    inp = session.get_inputs()[0]
    in_h = static_dim(inp.shape[2], default_size)
    in_w = static_dim(inp.shape[3], default_size)
    box_fmt = resolve_box_format(meta, default=default_box_fmt)
    return YoloSession(session, inp.name, (in_h, in_w), box_fmt, meta)


def run_yolo(
    yolo: YoloSession,
    bg: np.ndarray,
    *,
    conf_thres: float,
    iou_thres: float,
    max_det: int,
    expected_nc: int | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run YOLO inference + NMS, returning ``(boxes_xyxy_int, confs, cls_ids, probs)``."""
    h, w = bg.shape[:2]
    blob = letterbox_blob(bg, yolo.shape)
    raw = np.asarray(yolo.session.run(None, {yolo.input_name: blob})[0])[0]
    rows = raw.T if raw.shape[0] < raw.shape[1] else raw
    if rows.shape[1] < 5 or (
        expected_nc is not None and rows.shape[1] != 4 + expected_nc
    ):
        raise UnsupportedModelError(f'unexpected YOLO output shape {rows.shape}')

    probs = rows[:, 4:]
    confs = probs.max(axis=1)
    cls_ids = probs.argmax(axis=1)

    mask = confs >= conf_thres
    if not np.any(mask):
        empty_boxes = np.empty((0, 4), dtype=np.int64)
        empty_scores = np.empty((0,), dtype=np.float32)
        empty_cls = np.empty((0,), dtype=np.int64)
        empty_probs = np.empty((0, probs.shape[1]), dtype=probs.dtype)
        return empty_boxes, empty_scores, empty_cls, empty_probs

    boxes = decode_boxes(rows[mask, :4], (h, w), yolo.shape, yolo.box_fmt)
    confs, cls_ids, probs = confs[mask], cls_ids[mask], probs[mask]
    keep = nms_boxes(boxes, confs, iou_thres)[:max_det]
    clipped = np.clip(boxes[keep], (0, 0, 0, 0), (w, h, w, h)).astype(np.int64)
    return clipped, confs[keep], cls_ids[keep], probs[keep]
