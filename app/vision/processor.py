"""Per-client selection and image-space guidance."""

from time import perf_counter

from app.config import CONFIG
from app.guidance.direction import DirectionTracker
from app.vision.ball_detector import choose_candidate


class VisionProcessor:
    def __init__(self, detector):
        self.detector = detector
        self.tracker = DirectionTracker(CONFIG.confidence_threshold,
                                        CONFIG.direction_threshold,
                                        CONFIG.smoothing_alpha,
                                        CONFIG.direction_hysteresis,
                                        CONFIG.stale_timeout_ms)
        self.previous_bbox = None

    def process(self, frame):
        started = perf_counter()
        candidates = [candidate for candidate in self.detector.candidates(frame.image)
                      if candidate.confidence >= CONFIG.confidence_threshold]
        selected = choose_candidate(candidates, self.previous_bbox)
        if selected is None:
            self.previous_bbox = None
            self.tracker.reset()
            target = None
            status = "searching"
        else:
            self.previous_bbox = selected.bbox
            x1, _, x2, _ = selected.bbox
            x = max(0, min(1, (x1 + x2) / (2 * frame.width)))
            guidance = self.tracker.update(x, selected.confidence, perf_counter() * 1000)
            target = {"type": "ball", "bbox": list(selected.bbox),
                      "confidence": round(selected.confidence, 4),
                      "normalized_x": round(guidance.normalized_x, 4),
                      "pan": round(guidance.pan, 4),
                      "direction": guidance.direction}
            status = guidance.status
        return {"frame_id": frame.frame_id, "mode": "ball", "status": status,
                "target": target, "frame_width": frame.width, "frame_height": frame.height,
                "processing_ms": round((perf_counter() - started) * 1000, 1)}
