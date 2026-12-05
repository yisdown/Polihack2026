"""Measured, metadata-only SQLite sessions and local API lifecycle."""

import base64
import sqlite3
import time
from threading import Event
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.sessions import SessionStore
from app.vision.ball_detector import BallCandidate


def jpeg_payload():
    image = np.zeros((80, 100, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", image)
    assert ok
    return {"frame_id": 1, "mode": "ball",
            "image": base64.b64encode(encoded).decode("ascii")}


class Clock:
    value = 1000.0

    def __call__(self):
        return self.value


def frame(frame_id, mode, status, target=None, processing_ms=10, lost=False, ball=None):
    return {"frame_id": frame_id, "mode": mode, "status": status,
            "target": target, "ball_target": ball,
            "processing_ms": processing_ms, "target_lost_event": lost}


def test_session_metrics_are_measured_and_no_frames_are_stored(tmp_path):
    clock = Clock()
    store = SessionStore(tmp_path / "sessions.sqlite3", clock)
    session = store.create()
    clock.value = 1000.1
    store.record_frame(session["id"], frame(1, "ball", "searching", processing_ms=10))
    clock.value = 1000.3
    store.record_frame(session["id"], frame(2, "ball", "tracking",
                                           target={"confidence": .8}, processing_ms=20))
    clock.value = 1000.7
    store.record_frame(session["id"], frame(3, "ball", "aligned",
                                           target={"confidence": .9}, processing_ms=30))
    clock.value = 1000.8
    store.record_frame(session["id"], frame(4, "ball", "target_lost",
                                           processing_ms=40, lost=True))
    clock.value = 1001.0
    store.record_attempt(session["id"], "success")
    clock.value = 1001.5
    store.record_attempt(session["id"], "miss")
    clock.value = 1002.0
    summary = store.finish(session["id"])
    assert summary["duration_ms"] == 2000
    assert summary["processed_frames"] == 4
    assert summary["tracking_availability"] == .5
    assert summary["average_acquisition_ms"] == 300
    assert summary["average_alignment_ms"] == 400
    assert summary["average_confidence"] == .85
    assert summary["target_losses"] == 1
    assert summary["median_processing_ms"] == 25
    assert summary["p95_processing_ms"] == 40
    assert summary["attempts"] == 2
    assert summary["shot_accuracy"] == .5
    assert store.finish(session["id"])["ended_at_ms"] == summary["ended_at_ms"]
    assert store.list()[0]["id"] == session["id"]
    reopened = SessionStore(store.path, clock)
    assert reopened.get(session["id"])["shot_accuracy"] == .5
    assert reopened.get(session["id"])["status"] == "finished"
    with sqlite3.connect(store.path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(events)")}
    assert not columns.intersection({"image", "jpeg", "frame_bytes", "raw_frame"})


def test_empty_and_aim_sessions_report_unavailable_values(tmp_path):
    clock = Clock()
    store = SessionStore(tmp_path / "sessions.sqlite3", clock)
    empty = store.get(store.create()["id"])
    assert empty["tracking_availability"] is None
    assert empty["shot_accuracy"] is None
    session = store.create()
    clock.value = 1001.0
    store.record_frame(session["id"], frame(1, "aim", "tracking",
                                           target={"type": "goal"}, ball={"confidence": .7}))
    clock.value = 1001.2
    store.record_frame(session["id"], frame(2, "aim", "tracking",
                                           target={"type": "goal"}))
    summary = store.get(session["id"])
    assert summary["aim_ball_availability"] == .5
    assert summary["average_confidence"] == .7
    assert summary["shot_accuracy"] is None


def test_session_api_and_websocket_write_metadata(tmp_path):
    class FakeDetector:
        def candidates(self, image):
            return [BallCandidate((10, 10, 30, 30), .9)]

    store = SessionStore(tmp_path / "sessions.sqlite3")
    with patch("app.main.STORE", store), patch("app.main.load_detector", return_value=FakeDetector()):
        with TestClient(app) as client:
            assert "Session analytics" in client.get("/").text
            assert client.get("/static/js/analytics.js").status_code == 200
            assert client.get("/api/sessions").json() == {"sessions": []}
            response = client.post("/api/sessions")
            assert response.status_code == 201
            session_id = response.json()["id"]
            assert client.post(f"/api/sessions/{session_id}/events",
                               json={"type": "attempt", "outcome": "maybe"}).status_code == 422
            assert client.post(f"/api/sessions/{session_id}/events",
                               json={"type": "attempt", "outcome": "success", "image": "secret"}).status_code == 422
            with client.websocket_connect("/ws/vision") as socket:
                payload = jpeg_payload()
                payload["session_id"] = session_id
                socket.send_json(payload)
                result = socket.receive_json()
                assert result["target"]["type"] == "ball"
                assert "session_recording_error" not in result
            time.sleep(.02)
            assert client.post(f"/api/sessions/{session_id}/events",
                               json={"type": "attempt", "outcome": "success"}).status_code == 200
            summary = client.post(f"/api/sessions/{session_id}/finish").json()
            assert summary["status"] == "finished"
            assert summary["processed_frames"] == 1
            assert summary["attempts"] == 1
            assert client.get("/api/sessions").json()["sessions"][0]["id"] == session_id
            assert client.get(f"/api/sessions/{session_id}").json()["shot_accuracy"] == 1.0
            assert client.get("/api/sessions/not-found").status_code == 404


def test_vision_response_does_not_wait_for_sqlite_write(tmp_path):
    entered, release = Event(), Event()

    class SlowStore(SessionStore):
        def record_frame(self, session_id, result):
            entered.set()
            release.wait(timeout=2)
            return super().record_frame(session_id, result)

    class FakeDetector:
        def candidates(self, image):
            return [BallCandidate((10, 10, 30, 30), .9)]

    store = SlowStore(tmp_path / "slow.sqlite3")
    with patch("app.main.STORE", store), patch("app.main.load_detector", return_value=FakeDetector()):
        with TestClient(app) as client:
            session_id = client.post("/api/sessions").json()["id"]
            try:
                with client.websocket_connect("/ws/vision") as socket:
                    socket.send_json({**jpeg_payload(), "session_id": session_id})
                    result = socket.receive_json()
                    assert result["target"] is not None
                    assert result["server_elapsed_ms"] < 200
                    assert entered.wait(timeout=1)
                    assert store.get(session_id)["processed_frames"] == 0
                    release.set()
            finally:
                release.set()
            summary = client.post(f"/api/sessions/{session_id}/finish").json()
            assert summary["processed_frames"] == 1
