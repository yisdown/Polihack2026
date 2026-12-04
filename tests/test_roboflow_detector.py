"""Contract checks for the optional local Roboflow detector."""

import base64
import sys
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Config
from app.main import app, load_detector
from app.vision.roboflow_detector import RoboflowBallDetector, _safe_load_error, load_roboflow_detector


class FakeModel:
    def infer(self, image, **kwargs):
        assert isinstance(image, np.ndarray)
        assert image.shape == (80, 100, 3)
        assert kwargs["confidence"] == 0.15
        return [SimpleNamespace(predictions=[
            SimpleNamespace(class_name="dog", x=50, y=40, width=30, height=30,
                            confidence=.99),
            SimpleNamespace(class_name="soccerball", x=20, y=20, width=20, height=20,
                            confidence=.91),
            SimpleNamespace(class_name="soccerball", x=95, y=70, width=30, height=30,
                            confidence=.82),
            SimpleNamespace(class_name="soccerball", x=20, y=20, width=-3, height=5,
                            confidence=.95),
        ])]


def test_roboflow_predictions_select_soccerballs_and_bound_boxes():
    detector = RoboflowBallDetector(FakeModel())
    found = detector.candidates(np.zeros((80, 100, 3), dtype=np.uint8))
    assert [(item.bbox, item.confidence) for item in found] == [
        ((10, 10, 30, 30), .91), ((80, 55, 100, 80), .82)]


def test_roboflow_backend_requires_key_and_selects_project_version():
    with pytest.raises(RuntimeError, match="ROBOFLOW_API_KEY"):
        load_roboflow_detector("")
    with patch("app.main.CONFIG", Config(detector_backend="roboflow")), \
            patch.dict("app.main.os.environ", {"ROBOFLOW_API_KEY": "fake-test-key"}), \
            patch("app.main.load_roboflow_detector") as factory:
        load_detector()
        factory.assert_called_once_with("fake-test-key", "ball_detection-e6g8x-rd4cj/2")


def test_model_load_error_does_not_expose_private_key():
    def fail(**_kwargs):
        raise ValueError("request failed for fake-test-key")

    with patch.dict(sys.modules, {"inference": SimpleNamespace(get_model=fail)}):
        with pytest.raises(RuntimeError) as error:
            load_roboflow_detector("fake-test-key")
    assert "fake-test-key" not in str(error.value)


def test_model_load_error_identifies_access_denial_without_sdk_text():
    denied = type("RoboflowAPIForbiddenError", (Exception,), {})
    message = _safe_load_error(denied("invalid-test-key was denied"))
    assert "denied model access" in message
    assert "invalid-test-key" not in message


def test_roboflow_detector_reaches_live_websocket_without_exposing_key():
    image = np.zeros((80, 100, 3), dtype=np.uint8)
    encoded = cv2.imencode(".jpg", image)[1]
    payload = {"frame_id": 1, "mode": "ball",
               "image": base64.b64encode(encoded).decode("ascii")}
    with patch("app.main.CONFIG", Config(detector_backend="roboflow")), \
            patch("app.main.load_detector", return_value=RoboflowBallDetector(FakeModel())):
        with TestClient(app) as client:
            health = client.get("/api/health").json()
            assert health["detector"] == "roboflow"
            assert health["model"] == "ready"
            assert "api_key" not in str(health).lower()
            with client.websocket_connect("/ws/vision") as socket:
                socket.send_json(payload)
                result = socket.receive_json()
                assert result["candidate_count"] == 2
                assert result["max_candidate_confidence"] == .91
                assert result["target"]["direction"] == "left"
                assert result["target"]["bbox"] == [10, 10, 30, 30]
