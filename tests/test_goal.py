"""Synthetic ArUco frames exercise both-marker gating and image-space aim timing."""

import base64
from pathlib import Path
from xml.etree import ElementTree

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.config import Config
from app.main import app
from app.vision.frames import decode_frame
from app.vision.ball_detector import BallCandidate
from app.vision.goal_detector import GoalDetector, GoalTracker
from app.vision.processor import VisionProcessor
from scripts.generate_markers import generate


def marker_frame(left=True, right=True, swapped=False, left_x=80, right_x=480):
    image = np.full((360, 640, 3), 255, np.uint8)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for marker_id, x, enabled in ((0, left_x if not swapped else right_x, left),
                                  (1, right_x if not swapped else left_x, right)):
        if enabled:
            marker = cv2.aruco.generateImageMarker(dictionary, marker_id, 80)
            image[130:210, x:x + 80] = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)
    return image


def payload(image, mode="goal"):
    ok, encoded = cv2.imencode(".jpg", image)
    assert ok
    return {"frame_id": 1, "mode": mode,
            "image": base64.b64encode(encoded).decode("ascii")}


def test_two_markers_required_and_ordered():
    detector = GoalDetector()
    both = detector.detect(marker_frame())
    assert {marker["id"] for marker in both["markers"]} == {0, 1}
    assert abs(both["midpoint"][0] - 320) < 2
    assert detector.detect(marker_frame(right=False))["midpoint"] is None
    assert detector.detect(marker_frame(swapped=True))["midpoint"] is None


def test_goal_tracking_silences_missing_marker_and_requires_stable_aim():
    detector = GoalDetector()
    tracker = GoalTracker(Config(alignment_stable_ms=300))
    centered = detector.detect(marker_frame())
    one = detector.detect(marker_frame(right=False))
    assert tracker.update(centered, 640, 0)["status"] == "tracking"
    assert tracker.update(centered, 640, 250)["status"] == "tracking"
    aligned = tracker.update(centered, 640, 350)
    assert aligned["status"] == "aligned"
    assert aligned["target"]["direction"] == "center"
    lost = tracker.update(one, 640, 375)
    assert lost["target"] is None and lost["target_lost_event"]
    assert not tracker.update(one, 640, 500)["target_lost_event"]
    assert tracker.update(centered, 640, 625)["status"] == "tracking"
    assert tracker.update(centered, 640, 950)["status"] == "aligned"
    after_gap = tracker.update(centered, 640, 1550)
    assert after_gap["status"] == "tracking"
    assert after_gap["target_lost_event"] is True


def test_goal_direction_uses_marker_midpoint_in_image():
    detector = GoalDetector()
    assert GoalTracker().update(detector.detect(marker_frame(left_x=20, right_x=220)),
                                640, 0)["target"]["direction"] == "left"
    assert GoalTracker().update(detector.detect(marker_frame(left_x=400, right_x=540)),
                                640, 0)["target"]["direction"] == "right"


def test_goal_processor_skips_ball_model_and_reports_two_markers():
    frame = decode_frame(payload(marker_frame(), "goal"))
    result = VisionProcessor(None).process(frame)
    assert result["mode"] == "goal"
    assert result["marker_count"] == 2
    assert result["target"]["type"] == "goal"
    assert result["target"]["fresh"] is True


def test_aim_processor_tracks_ball_and_goal_independently():
    class FakeBallDetector:
        def candidates(self, image):
            return [BallCandidate((270, 230, 310, 270), .87)]

    processor = VisionProcessor(FakeBallDetector())
    both = processor.process(decode_frame(payload(marker_frame(), "aim")))
    assert both["target"]["type"] == "goal"
    assert both["ball_target"]["type"] == "ball"
    assert both["ball_target"]["confidence"] == .87
    assert both["candidate_count"] == 1
    assert both["marker_count"] == 2
    missing_goal = processor.process(decode_frame(payload(marker_frame(right=False), "aim")))
    assert missing_goal["target"] is None
    assert missing_goal["ball_target"]["type"] == "ball"


def test_goal_mode_websocket_works_without_yolo_model():
    from unittest.mock import patch

    with patch("app.main.load_detector", side_effect=RuntimeError("offline")):
        with TestClient(app) as client:
            assert client.get("/api/health").json()["goal_vision"] is True
            assert client.get("/api/health").json()["live_vision"] is False
            assert "<svg" in client.get("/api/goal-marker/left.svg").text
            with client.websocket_connect("/ws/vision") as socket:
                socket.send_json(payload(marker_frame(), "aim"))
                assert "model is unavailable" in socket.receive_json()["error"]
                socket.send_json(payload(marker_frame(), "goal"))
                result = socket.receive_json()
                assert result["marker_count"] == 2
                assert result["target"]["type"] == "goal"


def test_printable_marker_files_match_configured_ids(tmp_path: Path):
    left, right = generate(tmp_path, 0, 1)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for path, marker_id in ((left, 0), (right, 1)):
        root = ElementTree.parse(path).getroot()
        assert root.attrib["width"] == "210mm"
        assert root.attrib["height"] == "297mm"
        assert f"ID {marker_id}" in path.read_text()
        rectangles = [node for node in root if node.tag.endswith("g")][0]
        black_cells = {(int(node.attrib["x"]) - 45, int(node.attrib["y"]) - 69)
                       for node in rectangles}
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, 600)
        for row in range(6):
            for column in range(6):
                assert ((column * 20, row * 20) in black_cells) == (
                    marker[row * 100 + 50, column * 100 + 50] == 0)
        checked_in = Path("app/static/markers") / path.name
        assert checked_in.read_text() == path.read_text()
