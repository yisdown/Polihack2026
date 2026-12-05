"""Local Roboflow Inference adapter for the Universe soccerball model.

Roboflow retrieves model metadata and weights at startup. The model's infer()
method processes frames on this computer; no hosted prediction API is used.
"""

from collections.abc import Mapping
from math import isfinite
from threading import Lock

import numpy as np

from app.config import CONFIG
from app.vision.ball_detector import BallCandidate


MODEL_ID = "ball_detection-e6g8x-rd4cj/2"
BALL_CLASS = "soccerball"


def _safe_load_error(error: Exception) -> str:
    """Report a useful failure category without echoing SDK error text or keys."""
    kind = type(error).__name__
    if kind in {"RoboflowAPIForbiddenError", "RoboflowAPINotAuthorizedError"}:
        return "Roboflow denied model access; check the private API key and workspace permissions"
    if kind in {"RoboflowAPINotNotFoundError", "InvalidModelIDError", "ModelNotRecognisedError"}:
        return "Roboflow model ID was not found or is unavailable to this key"
    if kind in {"RoboflowAPIConnectionError", "RoboflowAPITimeoutError", "ConnectionError", "TimeoutError"}:
        return "Could not reach Roboflow to download model metadata or weights"
    if kind == "ModelDeploymentNotSupportedError":
        return "This Roboflow model cannot be loaded by local Inference"
    if kind in {"ModelArtefactError", "OSError", "PermissionError"}:
        return "Roboflow model files could not be downloaded or opened locally"
    return f"Roboflow model load failed ({kind}); report this error type"


def _field(value: object, name: str):
    return value.get(name) if isinstance(value, Mapping) else getattr(value, name, None)


def _candidates_from_response(response: object, width: int, height: int) -> list[BallCandidate]:
    """Convert Roboflow center-size boxes to bounded xyxy pixel coordinates."""
    predictions = _field(response, "predictions") or []
    candidates = []
    for prediction in predictions:
        class_name = _field(prediction, "class_name") or _field(prediction, "class")
        if str(class_name).casefold().replace(" ", "") != BALL_CLASS:
            continue
        try:
            confidence = float(_field(prediction, "confidence"))
            x = float(_field(prediction, "x"))
            y = float(_field(prediction, "y"))
            box_width = float(_field(prediction, "width"))
            box_height = float(_field(prediction, "height"))
        except (TypeError, ValueError):
            continue
        if (not all(isfinite(number) for number in
                    (confidence, x, y, box_width, box_height)) or
                not CONFIG.model_candidate_floor <= confidence <= 1 or box_width <= 0 or box_height <= 0):
            continue
        x1 = max(0, min(width, round(x - box_width / 2)))
        y1 = max(0, min(height, round(y - box_height / 2)))
        x2 = max(0, min(width, round(x + box_width / 2)))
        y2 = max(0, min(height, round(y + box_height / 2)))
        if x2 > x1 and y2 > y1:
            candidates.append(BallCandidate((x1, y1, x2, y2), confidence))
    return candidates


class RoboflowBallDetector:
    def __init__(self, model):
        self.model = model
        self.lock = Lock()

    def candidates(self, image: np.ndarray) -> list[BallCandidate]:
        height, width = image.shape[:2]
        with self.lock:
            responses = self.model.infer(image, confidence=CONFIG.model_candidate_floor)
        response = responses[0] if isinstance(responses, (list, tuple)) else responses
        return _candidates_from_response(response, width, height)


def load_roboflow_detector(api_key: str, model_id: str = MODEL_ID) -> RoboflowBallDetector:
    if not api_key:
        raise RuntimeError("Set ROBOFLOW_API_KEY locally to use the Roboflow detector")
    try:
        from inference import get_model
    except ImportError as error:
        raise RuntimeError("Install requirements-roboflow.txt to use the Roboflow detector") from error
    try:
        return RoboflowBallDetector(get_model(model_id=model_id, api_key=api_key))
    except Exception as error:
        # Do not put a possible API key from an SDK exception into /api/health.
        raise RuntimeError(_safe_load_error(error)) from None
