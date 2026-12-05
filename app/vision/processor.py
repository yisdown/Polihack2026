"""Per-client selection and image-space guidance."""

from time import perf_counter

from app.config import CONFIG
from app.vision.tracker import BallTracker
from app.vision.goal_detector import GoalDetector, GoalTracker


class VisionProcessor:
    def __init__(self, detector):
        self.detector = detector
        self.tracker = BallTracker(CONFIG)
        self.goal_detector = GoalDetector(CONFIG)
        self.goal_tracker = GoalTracker(CONFIG)
        self.mode = None

    def process(self, frame):
        started = perf_counter()
        if frame.mode != self.mode:
            self.tracker = BallTracker(CONFIG)
            self.goal_tracker = GoalTracker(CONFIG)
            self.mode = frame.mode
        ball_result = None
        if frame.mode in {"ball", "aim"}:
            if self.detector is None:
                raise ValueError("Live ball model is unavailable")
            candidates = self.detector.candidates(frame.image)
            ball_result = self.tracker.update(candidates, frame.width, perf_counter() * 1000)
            extra = {"candidate_count": len(candidates),
                     "max_candidate_confidence": round(max((item.confidence for item in candidates), default=0.0), 4)}
        else:
            extra = {"candidate_count": 0, "max_candidate_confidence": 0.0}
        if frame.mode == "ball":
            result = ball_result
        else:
            detection = self.goal_detector.detect(frame.image)
            result = self.goal_tracker.update(detection, frame.width, perf_counter() * 1000)
            if frame.mode == "aim":
                extra.update({"ball_target": ball_result["target"],
                              "ball_track": ball_result["track"],
                              "ball_status": ball_result["status"],
                              "ball_detection_age_ms": ball_result["detection_age_ms"]})
        return {"frame_id": frame.frame_id, "mode": frame.mode, **result,
                "frame_width": frame.width, "frame_height": frame.height,
                "processing_ms": round((perf_counter() - started) * 1000, 1), **extra}
