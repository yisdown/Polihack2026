"""Validate and decode JPEG frames received over the vision WebSocket."""

import base64
import binascii
import math
from dataclasses import dataclass

import cv2
import numpy as np

from app.config import CONFIG


class FrameError(ValueError):
    pass


@dataclass(frozen=True)
class Frame:
    frame_id: int
    mode: str
    image: np.ndarray
    width: int
    height: int
    captured_at_ms: float | None = None


def decode_frame(payload: object) -> Frame:
    if not isinstance(payload, dict):
        raise FrameError("Frame must be a JSON object")
    frame_id = payload.get("frame_id")
    if isinstance(frame_id, bool) or not isinstance(frame_id, int) or frame_id < 0:
        raise FrameError("frame_id must be a non-negative integer")
    mode = payload.get("mode")
    if mode not in {"ball", "goal", "aim"}:
        raise FrameError("mode must be ball, goal, or aim")
    captured_at_ms = payload.get("captured_at_ms")
    if captured_at_ms is not None and (isinstance(captured_at_ms, bool) or
            not isinstance(captured_at_ms, (int, float)) or
            not math.isfinite(captured_at_ms) or captured_at_ms < 0):
        raise FrameError("captured_at_ms must be a non-negative number")
    data = payload.get("image")
    if not isinstance(data, str) or not data or len(data) > (CONFIG.maximum_frame_bytes * 4 // 3 + 8):
        raise FrameError("JPEG frame is empty or too large")
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError) as error:
        raise FrameError("image must be base64-encoded JPEG") from error
    if len(raw) > CONFIG.maximum_frame_bytes or not raw.startswith(b"\xff\xd8"):
        raise FrameError("image must be a JPEG within the size limit")
    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise FrameError("JPEG could not be decoded")
    height, width = image.shape[:2]
    if width > CONFIG.maximum_frame_width or height > CONFIG.maximum_frame_height:
        raise FrameError("Frame dimensions exceed the configured limit")
    return Frame(frame_id, mode, image, width, height, captured_at_ms)
