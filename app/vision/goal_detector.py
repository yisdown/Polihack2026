"""Two-marker goal center in image coordinates; no pose or distance estimate."""

import cv2

from app.config import CONFIG
from app.guidance.direction import DirectionTracker


class GoalDetector:
    def __init__(self, config=CONFIG):
        self.config = config
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.detector = cv2.aruco.ArucoDetector(dictionary)

    def detect(self, image):
        corners, ids, _ = self.detector.detectMarkers(image)
        markers = []
        if ids is not None:
            for marker_id, points in zip(ids.flatten(), corners):
                marker_id = int(marker_id)
                if marker_id not in {self.config.goal_left_marker_id, self.config.goal_right_marker_id}:
                    continue
                points = points.reshape(4, 2)
                x1, y1 = points.min(axis=0)
                x2, y2 = points.max(axis=0)
                markers.append({"id": marker_id,
                                "center": [round(float(points[:, 0].mean()), 1),
                                           round(float(points[:, 1].mean()), 1)],
                                "bbox": [round(float(x1)), round(float(y1)),
                                         round(float(x2)), round(float(y2))]})
        by_id = {marker["id"]: marker for marker in markers}
        left = by_id.get(self.config.goal_left_marker_id)
        right = by_id.get(self.config.goal_right_marker_id)
        # A reversed pair is likely misplaced; never infer a goal center from it.
        if left is None or right is None or left["center"][0] >= right["center"][0]:
            return {"markers": markers, "midpoint": None}
        return {"markers": markers,
                "midpoint": [(left["center"][0] + right["center"][0]) / 2,
                             (left["center"][1] + right["center"][1]) / 2]}


class GoalTracker:
    def __init__(self, config=CONFIG):
        self.config = config
        self.direction = DirectionTracker(0.0, config.direction_threshold,
                                          config.smoothing_alpha,
                                          config.direction_hysteresis,
                                          config.stale_timeout_ms)
        self.last_fresh_ms = None
        self.aligned_since_ms = None
        self.visible = False
        self.lost_state = False

    def update(self, detection, width, now_ms):
        midpoint = detection["midpoint"]
        markers = detection["markers"]
        expired = (self.visible and self.last_fresh_ms is not None and
                   now_ms - self.last_fresh_ms > self.config.stale_timeout_ms)
        if expired:
            self.direction.reset()
            self.aligned_since_ms = None
            self.visible = False
            self.lost_state = True
        if midpoint is None:
            lost_event = self.visible or expired
            self.visible = False
            self.aligned_since_ms = None
            self.direction.reset()
            if lost_event:
                self.lost_state = True
            return {"status": "target_lost" if self.lost_state else "searching",
                    "target": None, "track": None, "target_lost_event": lost_event,
                    "detection_age_ms": None if self.last_fresh_ms is None else
                        round(max(0, now_ms - self.last_fresh_ms), 1),
                    "markers": markers, "marker_count": len(markers)}
        guidance = self.direction.update(max(0, min(1, midpoint[0] / width)), 1.0, now_ms)
        self.visible = True
        self.lost_state = False
        self.last_fresh_ms = now_ms
        if guidance.direction == "center":
            if self.aligned_since_ms is None:
                self.aligned_since_ms = now_ms
            status = ("aligned" if now_ms - self.aligned_since_ms >= self.config.alignment_stable_ms
                      else "tracking")
        else:
            self.aligned_since_ms = None
            status = "tracking"
        return {"status": status,
                "target": {"type": "goal", "fresh": True,
                           "center": [round(v, 1) for v in midpoint],
                           "normalized_x": round(guidance.normalized_x, 4),
                           "pan": round(guidance.pan, 4),
                           "direction": guidance.direction},
                "track": None, "target_lost_event": expired,
                "detection_age_ms": 0, "markers": markers, "marker_count": len(markers)}
