"""Horizontal image-space guidance shared by simulation and future live vision."""

from dataclasses import dataclass
from math import isfinite
from typing import Optional


def clamp_pan(normalized_x: float) -> float:
    if not isfinite(normalized_x):
        raise ValueError("Target position must be finite")
    return max(-1.0, min(1.0, 2.0 * normalized_x - 1.0))


def direction_for_pan(pan: float, threshold: float = 0.15) -> str:
    if not isfinite(pan) or not 0 <= threshold < 1:
        raise ValueError("Invalid pan or threshold")
    return "left" if pan < -threshold else "right" if pan > threshold else "center"


@dataclass(frozen=True)
class Guidance:
    normalized_x: float
    pan: float
    direction: str
    confidence: float
    status: str


class DirectionTracker:
    """EMA and hysteresis; one instance is needed for each tracked target."""

    def __init__(self, confidence_threshold: float = 0.45, threshold: float = 0.15,
                 alpha: float = 0.35, hysteresis: float = 0.04,
                 stale_timeout_ms: int = 500):
        if not 0 <= confidence_threshold <= 1 or not 0 <= threshold < 1:
            raise ValueError("Invalid confidence or direction threshold")
        if not 0 < alpha <= 1 or not 0 <= hysteresis < threshold:
            raise ValueError("Invalid smoothing parameters")
        if stale_timeout_ms <= 0:
            raise ValueError("Stale timeout must be positive")
        self.confidence_threshold = confidence_threshold
        self.threshold = threshold
        self.alpha = alpha
        self.hysteresis = hysteresis
        self.stale_timeout_ms = stale_timeout_ms
        self.reset()

    def reset(self) -> None:
        self.smoothed_pan: Optional[float] = None
        self.direction = "center"
        self.last_valid_ms: Optional[float] = None

    def update(self, normalized_x: Optional[float], confidence: float,
               now_ms: float) -> Optional[Guidance]:
        if not isfinite(now_ms) or not isfinite(confidence):
            raise ValueError("Time and confidence must be finite")
        if normalized_x is None or confidence < self.confidence_threshold:
            self.reset()
            return None
        if not 0 <= confidence <= 1:
            raise ValueError("Confidence must be between 0 and 1")
        raw_pan = clamp_pan(normalized_x)
        self.smoothed_pan = (raw_pan if self.smoothed_pan is None else
                             self.alpha * raw_pan + (1 - self.alpha) * self.smoothed_pan)
        p, t, h = self.smoothed_pan, self.threshold, self.hysteresis
        if self.direction == "left":
            self.direction = "center" if p > -t + h else "left"
        elif self.direction == "right":
            self.direction = "center" if p < t - h else "right"
        else:
            self.direction = direction_for_pan(p, t + h)
        self.last_valid_ms = now_ms
        return Guidance((p + 1) / 2, p, self.direction, confidence,
                        "aligned" if self.direction == "center" else "tracking")

    def current(self, now_ms: float) -> Optional[Guidance]:
        """Never return a direction from a stale or absent observation."""
        if self.last_valid_ms is None or now_ms - self.last_valid_ms > self.stale_timeout_ms:
            self.reset()
            return None
        if self.smoothed_pan is None:
            return None
        return Guidance((self.smoothed_pan + 1) / 2, self.smoothed_pan,
                        self.direction, 0.0,
                        "aligned" if self.direction == "center" else "tracking")
