"""Per-client ball identity, temporal gating and clearly labeled retained boxes."""

from math import hypot

from app.config import CONFIG
from app.guidance.direction import DirectionTracker
from app.vision.ball_detector import _iou, choose_candidate


def _associated(first, second):
    if _iou(first, second) >= 0.08:
        return True
    fx, fy = (first[0] + first[2]) / 2, (first[1] + first[3]) / 2
    sx, sy = (second[0] + second[2]) / 2, (second[1] + second[3]) / 2
    size = max(first[2] - first[0], first[3] - first[1], 1)
    return hypot(fx - sx, fy - sy) <= size * 2.0


class BallTracker:
    def __init__(self, config=CONFIG):
        self.config = config
        self.direction = DirectionTracker(config.retention_confidence_threshold,
                                          config.direction_threshold,
                                          config.smoothing_alpha,
                                          config.direction_hysteresis,
                                          config.stale_timeout_ms)
        self.next_id = 1
        self.active_id = None
        self.bbox = None
        self.tentative_bbox = None
        self.tentative_count = 0
        self.tentative_last_ms = None
        self.last_fresh_ms = None
        self.last_direction = None
        self.last_confidence = None
        self.aligned_since_ms = None
        self.lost_state = False

    def _response(self, status, target=None, track=None, lost_event=False, candidate_confidence=None):
        return {"status": status, "target": target, "track": track,
                "target_lost_event": lost_event,
                "detection_age_ms": None if self.last_fresh_ms is None else
                    round(max(0, self.now_ms - self.last_fresh_ms), 1),
                "candidate_confidence": candidate_confidence}

    def _miss(self):
        if self.tentative_last_ms is not None and self.now_ms - self.tentative_last_ms > self.config.stale_timeout_ms:
            self.tentative_bbox = None
            self.tentative_count = 0
            self.tentative_last_ms = None
        self.aligned_since_ms = None
        if self.active_id is not None:
            age = self.now_ms - self.last_fresh_ms
            if age <= self.config.stale_timeout_ms:
                return self._response("tracking", track={"id": self.active_id,
                                      "bbox": list(self.bbox), "fresh": False,
                                      "last_direction": self.last_direction,
                                      "last_confidence": self.last_confidence,
                                      "age_ms": round(age, 1)})
            self.active_id = None
            self.bbox = None
            self.direction.reset()
            self.lost_state = True
            return self._response("target_lost", lost_event=True)
        return self._response("target_lost" if self.lost_state else "searching")

    def update(self, candidates, width, now_ms):
        self.now_ms = now_ms
        lost_event = False
        if self.active_id is not None and self.last_fresh_ms is not None:
            if now_ms - self.last_fresh_ms > self.config.stale_timeout_ms:
                # Expire the old identity, then let a fresh candidate start a new one.
                lost = self._miss()
                lost_event = lost["target_lost_event"]
        if self.active_id is not None:
            associated = [candidate for candidate in candidates
                          if candidate.confidence >= self.config.retention_confidence_threshold
                          and _associated(candidate.bbox, self.bbox)]
            selected = choose_candidate(associated, self.bbox)
        else:
            selected = choose_candidate([candidate for candidate in candidates
                                         if candidate.confidence >= self.config.confidence_threshold
                                         or (self.tentative_bbox is not None
                                             and candidate.confidence >= self.config.retention_confidence_threshold
                                             and _associated(candidate.bbox, self.tentative_bbox))],
                                        self.tentative_bbox)
        if selected is None:
            result = self._miss()
            result["target_lost_event"] = result["target_lost_event"] or lost_event
            return result

        if self.active_id is None:
            if self.tentative_bbox is not None and _associated(selected.bbox, self.tentative_bbox):
                self.tentative_count += 1
            else:
                self.tentative_count = 1
            self.tentative_bbox = selected.bbox
            self.tentative_last_ms = now_ms
            if self.tentative_count < self.config.target_acquisition_frames:
                return self._response("searching", candidate_confidence=round(selected.confidence, 4))
            self.active_id = self.next_id
            self.next_id += 1
            self.bbox = selected.bbox
            self.direction.reset()
            self.tentative_count = 0
            self.tentative_bbox = None
            self.tentative_last_ms = None
            self.lost_state = False
        else:
            alpha = self.config.bbox_smoothing_alpha
            self.bbox = tuple(int(round(alpha * new + (1 - alpha) * old))
                              for old, new in zip(self.bbox, selected.bbox))

        self.last_fresh_ms = now_ms
        self.last_confidence = selected.confidence
        x1, _, x2, _ = self.bbox
        normalized_x = max(0, min(1, (x1 + x2) / (2 * width)))
        guidance = self.direction.update(normalized_x, selected.confidence, now_ms)
        self.last_direction = guidance.direction
        if guidance.direction == "center":
            if self.aligned_since_ms is None:
                self.aligned_since_ms = now_ms
            status = ("aligned" if now_ms - self.aligned_since_ms >= self.config.alignment_stable_ms
                      else "tracking")
        else:
            self.aligned_since_ms = None
            status = "tracking"
        return self._response(status, target={"type": "ball", "id": self.active_id,
                              "bbox": list(self.bbox), "raw_bbox": list(selected.bbox),
                              "confidence": round(selected.confidence, 4),
                              "normalized_x": round(guidance.normalized_x, 4),
                              "pan": round(guidance.pan, 4), "direction": guidance.direction,
                              "fresh": True}, lost_event=lost_event)
