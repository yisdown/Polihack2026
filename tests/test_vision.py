import base64
import time
from unittest.mock import patch
import pytest

import cv2
import numpy as np
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from app.vision.ball_detector import BallCandidate, BallDetector, choose_candidate
from app.vision.frames import FrameError, decode_frame
from app.vision.processor import VisionProcessor


def jpeg_payload(frame_id=1, width=100, height=80):
    image = np.zeros((height, width, 3), dtype=np.uint8)
    _, encoded = cv2.imencode(".jpg", image)
    return {"frame_id": frame_id, "mode": "ball",
            "image": base64.b64encode(encoded).decode("ascii")}


def test_invalid_frames():
    good = jpeg_payload()
    assert decode_frame(good).width == 100
    assert decode_frame(jpeg_payload(width=720, height=960)).height == 960
    for bad in [{}, {**good, "frame_id": True}, {**good, "mode": "unknown"},
                {**good, "image": "!!!"}, jpeg_payload(width=1290), jpeg_payload(height=1290)]:
        try:
            decode_frame(bad)
            assert False, "Expected FrameError"
        except FrameError:
            pass


def test_candidate_prefers_tracked_ball_then_confidence():
    near = BallCandidate((10, 10, 30, 30), .6)
    far = BallCandidate((70, 10, 90, 30), .95)
    assert choose_candidate([near, far]) == far
    assert choose_candidate([near, far], (11, 11, 31, 31)) == near


def test_sports_ball_mapping_and_processing():
    class Box:
        conf = [.9]
        xyxy = [[10, 10, 30, 30]]

    class Result:
        boxes = [Box()]

    class Model:
        names = {0: "person", 32: "sports ball"}

        def predict(self, image, **kwargs):
            assert kwargs["classes"] == [32]
            return [Result()]

    detector = BallDetector(Model())
    processor = VisionProcessor(detector)
    first = processor.process(decode_frame(jpeg_payload()))
    assert first["target"]["type"] == "ball"
    result = processor.process(decode_frame({**jpeg_payload(frame_id=2), "captured_at_ms": 123.5}))
    assert result["target"]["bbox"] == [10, 10, 30, 30]
    assert result["target"]["bbox_normalized"] == [0.1, 0.125, 0.3, 0.375]
    assert result["frame_width"] == 100 and result["frame_height"] == 80
    assert result["model_input_size_requested"] == 640
    assert result["captured_at_ms"] == 123.5
    assert result["target"]["direction"] == "left"
    assert result["max_candidate_confidence"] == .9
    assert result["processing_ms"] >= 0
    assert result["inference_ms"] >= 0
    assert result["raw_candidates"][0]["bbox"] == [10, 10, 30, 30]


def test_capture_timestamp_is_echoed_and_validated():
    payload = {**jpeg_payload(), "captured_at_ms": 123.5}
    assert decode_frame(payload).captured_at_ms == 123.5
    for bad in (-1, float("nan"), True, "123"):
        with pytest.raises(FrameError):
            decode_frame({**payload, "captured_at_ms": bad})


def test_websocket_rejects_bad_frame_and_accepts_good_one():
    class FakeDetector:
        def candidates(self, image):
            return [BallCandidate((10, 10, 30, 30), .9)]

    with patch("app.main.load_detector", return_value=FakeDetector()):
        with TestClient(app) as client:
            assert client.get("/api/health").json()["live_vision"] is True
            with client.websocket_connect("/ws/vision") as socket:
                socket.send_text("not-json")
                assert "error" in socket.receive_json()
                socket.send_json([])
                assert "error" in socket.receive_json()
                socket.send_json(jpeg_payload())
                result = socket.receive_json()
                assert result["frame_id"] == 1
                assert result["target"]["type"] == "ball"
                assert result["decode_ms"] >= 0
                assert result["storage_ms"] is None
                assert result["storage_queue_depth"] == 0
                assert result["server_elapsed_ms"] >= result["decode_ms"]
                socket.send_json(jpeg_payload())
                assert socket.receive_json()["status"] == "dropped"
                socket.send_json(jpeg_payload(frame_id=2))
                assert socket.receive_json()["status"] == "throttled"
                time.sleep(.14)
                socket.send_json(jpeg_payload(frame_id=2))
                result = socket.receive_json()
                assert result["target"]["type"] == "ball"


def test_websocket_rejects_cross_origin_browser_connection():
    with patch("app.main.load_detector", return_value=object()):
        with TestClient(app) as client:
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect("/ws/vision", headers={"origin": "https://unrelated.example"}):
                    pass


@pytest.mark.parametrize("url,origin", [
    ("ws://testserver/ws/vision", "http://testserver"),
    ("wss://testserver/ws/vision", "https://testserver"),
])
def test_websocket_accepts_same_origin_browser_connection(url, origin):
    with patch("app.main.load_detector", return_value=object()):
        with TestClient(app) as client:
            with client.websocket_connect(url, headers={"origin": origin}) as socket:
                socket.send_text("not-json")
                assert "error" in socket.receive_json()
