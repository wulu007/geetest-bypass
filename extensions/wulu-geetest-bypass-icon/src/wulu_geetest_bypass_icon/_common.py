"""Shared image decoding, box geometry, and exception types for icon solvers."""

from __future__ import annotations

import cv2
import numpy as np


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
