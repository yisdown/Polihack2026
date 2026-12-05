"""Public MVP configuration."""

from dataclasses import dataclass
import os


def _integer(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _number(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Config:
    app_name: str = "BlindKick AI"
    confidence_threshold: float = _number("BLINDKICK_ACQUIRE_CONFIDENCE", 0.40)
    retention_confidence_threshold: float = _number("BLINDKICK_RETAIN_CONFIDENCE", 0.25)
    model_candidate_floor: float = 0.15
    target_acquisition_frames: int = _integer("BLINDKICK_ACQUISITION_FRAMES", 1)
    alignment_stable_ms: int = _integer("BLINDKICK_ALIGNMENT_MS", 300)
    bbox_smoothing_alpha: float = 0.45
    direction_threshold: float = 0.15
    direction_hysteresis: float = 0.04
    smoothing_alpha: float = 0.35
    stale_timeout_ms: int = _integer("BLINDKICK_LOSS_MS", 500)
    pulse_interval_ms: int = 400
    maximum_frame_fps: int = _integer("BLINDKICK_FPS", 8)
    model_input_size: int = _integer("BLINDKICK_MODEL_SIZE", 640)
    capture_width: int = _integer("BLINDKICK_CAPTURE_WIDTH", 640)
    capture_height: int = _integer("BLINDKICK_CAPTURE_HEIGHT", 720)
    jpeg_quality: float = _number("BLINDKICK_JPEG_QUALITY", 0.82)
    maximum_frame_bytes: int = 1_500_000
    maximum_frame_width: int = 1280
    maximum_frame_height: int = 1280
    model_path: str = os.getenv("BLINDKICK_MODEL_PATH", "yolo11n.pt")
    detector_backend: str = os.getenv("BLINDKICK_DETECTOR", "yolo").lower()
    roboflow_model_id: str = "ball_detection-e6g8x-rd4cj/2"
    goal_left_marker_id: int = _integer("BLINDKICK_GOAL_LEFT_ID", 0)
    goal_right_marker_id: int = _integer("BLINDKICK_GOAL_RIGHT_ID", 1)
    database_path: str = os.getenv(
        "BLINDKICK_DB_PATH",
        "/tmp/blindkick-sessions.sqlite3" if os.getenv("VERCEL") else "data/sessions.sqlite3",
    )

    def __post_init__(self):
        if not (0 < self.model_candidate_floor < self.retention_confidence_threshold < self.confidence_threshold <= 1):
            raise ValueError("Confidence thresholds must satisfy 0 < model floor < retain < acquire <= 1")
        if not (1 <= self.target_acquisition_frames <= 10 and
                0 < self.alignment_stable_ms <= 5000 and 100 <= self.stale_timeout_ms <= 5000):
            raise ValueError("Invalid acquisition or timing configuration")
        if not (1 <= self.maximum_frame_fps <= 30 and
                self.model_input_size in {640, 960} and 160 <= self.capture_width <= 1280 and
                160 <= self.capture_height <= self.maximum_frame_height and
                0.3 <= self.jpeg_quality <= 0.95):
            raise ValueError("Invalid capture or model configuration")
        if self.detector_backend not in {"yolo", "roboflow"}:
            raise ValueError("BLINDKICK_DETECTOR must be yolo or roboflow")
        if (not 0 <= self.goal_left_marker_id < 50 or
                not 0 <= self.goal_right_marker_id < 50 or
                self.goal_left_marker_id == self.goal_right_marker_id):
            raise ValueError("Goal marker IDs must be distinct values from DICT_4X4_50")


CONFIG = Config()
