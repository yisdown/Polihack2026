"""Per-client selection and image-space guidance."""

from time import perf_counter

from app.config import CONFIG
from app.vision.tracker import BallTracker
from app.vision.goal_detector import GoalDetector, GoalTracker


class VisionProcessor:
    def __init__(self, detector, config=CONFIG, clock=perf_counter):
        self.detector = detector
        self.config = config
        self.clock = clock
        self.tracker = BallTracker(config)
        self.goal_detector = GoalDetector(config)
        self.goal_tracker = GoalTracker(config)
        self.mode = None

    def process(self, frame):
        started = perf_counter()
        if frame.mode != self.mode:
            self.tracker = BallTracker(self.config)
            self.goal_tracker = GoalTracker(self.config)
            self.mode = frame.mode
        ball_result = None
        inference_ms = None
        if frame.mode in {"ball", "aim"}:
            if self.detector is None:
                raise ValueError("Live ball model is unavailable")
            inference_started = perf_counter()
            candidates = self.detector.candidates(frame.image)
            inference_ms = round((perf_counter() - inference_started) * 1000, 1)
            ball_result = self.tracker.update(candidates, frame.width, self.clock() * 1000)
            extra = {"candidate_count": len(candidates),
                     "max_candidate_confidence": round(max((item.confidence for item in candidates), default=0.0), 4),
                     "raw_candidates": [{"bbox": list(item.bbox), "confidence": round(item.confidence, 4)}
                                        for item in sorted(candidates, key=lambda candidate: candidate.confidence, reverse=True)[:5]]}
        else:
            extra = {"candidate_count": 0, "max_candidate_confidence": 0.0, "raw_candidates": []}
        if frame.mode == "ball":
            result = ball_result
        else:
            detection = self.goal_detector.detect(frame.image)
            result = self.goal_tracker.update(detection, frame.width, self.clock() * 1000)
            if frame.mode == "aim":
                extra.update({"ball_target": ball_result["target"],
                              "ball_track": ball_result["track"],
                              "ball_status": ball_result["status"],
                              "ball_detection_age_ms": ball_result["detection_age_ms"]})
        response = {"frame_id": frame.frame_id, "mode": frame.mode, **result,
                    "frame_width": frame.width, "frame_height": frame.height,
                    "captured_at_ms": frame.captured_at_ms,
                    "model_input_size_requested": self.config.model_input_size if frame.mode in {"ball", "aim"} else None,
                    "processing_ms": round((perf_counter() - started) * 1000, 1),
                    "inference_ms": inference_ms, **extra}
        for key in ("target", "track", "ball_target", "ball_track"):
            item = response.get(key)
            if item and item.get("bbox"):
                item["bbox_normalized"] = _normalized_box(item["bbox"], frame.width, frame.height)
            if item and item.get("raw_bbox"):
                item["raw_bbox_normalized"] = _normalized_box(item["raw_bbox"], frame.width, frame.height)
        for marker in response.get("markers", []):
            marker["bbox_normalized"] = _normalized_box(marker["bbox"], frame.width, frame.height)
        return response


def _normalized_box(bbox, width, height):
    return [round(max(0, min(1, value / divisor)), 6)
            for value, divisor in zip(bbox, (width, height, width, height))]
