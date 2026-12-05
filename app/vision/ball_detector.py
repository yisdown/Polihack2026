"""YOLO11 Nano COCO sports-ball detection; one model instance per application."""

from dataclasses import dataclass
from threading import Lock
from typing import Optional

import numpy as np

from app.config import CONFIG


@dataclass(frozen=True)
class BallCandidate:
    bbox: tuple[int, int, int, int]
    confidence: float


def _iou(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> float:
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[2], second[2])
    bottom = min(first[3], second[3])
    intersection = max(0, right - left) * max(0, bottom - top)
    area_a = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    area_b = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def choose_candidate(candidates: list[BallCandidate], previous_bbox: Optional[tuple[int, int, int, int]] = None) -> Optional[BallCandidate]:
    if not candidates:
        return None
    if previous_bbox is not None:
        overlapping = [(candidate, _iou(candidate.bbox, previous_bbox)) for candidate in candidates]
        best, overlap = max(overlapping, key=lambda pair: pair[1])
        if overlap >= 0.15:
            return best
    return max(candidates, key=lambda candidate: candidate.confidence)


class BallDetector:
    def __init__(self, model):
        self.model = model
        self.lock = Lock()
        names = model.names
        self.ball_class = next((int(key) for key, name in names.items()
                                if str(name).lower() == "sports ball"), None)
        if self.ball_class is None:
            raise RuntimeError("YOLO model has no COCO sports ball class")

    def candidates(self, image: np.ndarray) -> list[BallCandidate]:
        # Ultralytics predict is guarded because a single model is shared across clients.
        with self.lock:
            results = self.model.predict(image, classes=[self.ball_class], verbose=False,
                                         conf=CONFIG.model_candidate_floor, imgsz=CONFIG.model_input_size)
        found = []
        for result in results:
            for box in result.boxes:
                confidence = float(box.conf[0])
                coords = tuple(int(round(float(value))) for value in box.xyxy[0])
                found.append(BallCandidate(coords, confidence))
        return found
