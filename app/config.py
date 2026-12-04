"""Public MVP configuration."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    app_name: str = "BlindKick AI"
    confidence_threshold: float = 0.45
    direction_threshold: float = 0.15
    direction_hysteresis: float = 0.04
    smoothing_alpha: float = 0.35
    stale_timeout_ms: int = 500
    pulse_interval_ms: int = 400
    maximum_frame_fps: int = 8
    maximum_frame_bytes: int = 1_500_000
    maximum_frame_width: int = 1280
    maximum_frame_height: int = 720
    model_path: str = "yolo11n.pt"


CONFIG = Config()
