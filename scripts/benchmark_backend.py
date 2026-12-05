"""Replay local football frames through the full in-process WebSocket, with/without analytics.

This excludes Safari capture, LAN transfer, rendering, and audio. No frames are saved.
"""

import argparse
import base64
from tempfile import TemporaryDirectory
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from unittest.mock import patch
import sys

import cv2
from fastapi.testclient import TestClient
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.benchmark_vision import load_frames, percentile, prepare
from app.main import app
from app.sessions import SessionStore
from app.vision.ball_detector import BallDetector


def run(client, samples, use_analytics):
    session_id = client.post("/api/sessions").json()["id"] if use_analytics else None
    round_trips, server_times, storage_times = [], [], []
    statuses = {}
    started = perf_counter()
    with client.websocket_connect("/ws/vision") as socket:
        for index, image in enumerate(samples):
            ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 82])
            if not ok:
                raise ValueError("JPEG encoding failed")
            payload = {"frame_id": index, "mode": "ball", "image": base64.b64encode(jpeg).decode("ascii")}
            if session_id:
                payload["session_id"] = session_id
            while True:
                sent = perf_counter()
                socket.send_json(payload)
                result = socket.receive_json()
                if result["status"] == "throttled":
                    sleep((result["next_frame_after_ms"] + 2) / 1000)
                    continue
                if "error" in result:
                    raise ValueError(result["error"])
                round_trips.append((perf_counter() - sent) * 1000)
                server_times.append(result["server_elapsed_ms"])
                if result["storage_ms"] is not None:
                    storage_times.append(result["storage_ms"])
                statuses[result["status"]] = statuses.get(result["status"], 0) + 1
                break
    duration = perf_counter() - started
    summary = client.post(f"/api/sessions/{session_id}/finish").json() if session_id else None
    return {"analytics": use_analytics, "frames": len(samples), "processed_fps": round(len(samples) / duration, 2),
            "median_round_trip_ms": round(median(round_trips), 1),
            "p95_round_trip_ms": round(percentile(round_trips, .95), 1),
            "median_server_ms": round(median(server_times), 1),
            "p95_server_ms": round(percentile(server_times, .95), 1),
            "median_async_sqlite_ms": round(median(storage_times), 1) if storage_times else None,
            "recorded_frames": summary["processed_frames"] if summary else None,
            "statuses": statuses}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--model", default="yolo11s.pt")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    images = [prepare(sample.image, 640, 960, .82)[0]
              for sample in load_frames([args.source], args.frames, .125)]
    detector = BallDetector(YOLO(args.model))
    detector.candidates(images[0])  # Exclude first-use model setup from the paired comparison.
    with TemporaryDirectory() as directory:
        store = SessionStore(Path(directory) / "benchmark.sqlite3")
        with patch("app.main.STORE", store), patch("app.main.load_detector", return_value=detector):
            with TestClient(app) as client:
                print(run(client, images, False))
                print(run(client, images, True))


if __name__ == "__main__":
    main()
