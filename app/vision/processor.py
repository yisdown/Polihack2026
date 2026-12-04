"""Per-client selection and image-space guidance."""

from time import perf_counter

from app.config import CONFIG
from app.vision.tracker import BallTracker


class VisionProcessor:
    def __init__(self, detector):
        self.detector = detector
        self.tracker = BallTracker(CONFIG)

    def process(self, frame):
        started = perf_counter()
        candidates = self.detector.candidates(frame.image)
        result = self.tracker.update(candidates, frame.width, perf_counter() * 1000)
        return {"frame_id": frame.frame_id, "mode": "ball", **result,
                "frame_width": frame.width, "frame_height": frame.height,
                "processing_ms": round((perf_counter() - started) * 1000, 1),
                "candidate_count": len(candidates),
                "max_candidate_confidence": round(max((item.confidence for item in candidates), default=0.0), 4)}
