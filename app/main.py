"""Single-origin application with local, rate-limited vision inference."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import CONFIG
from app.vision.ball_detector import BallDetector
from app.vision.frames import FrameError, decode_frame
from app.vision.processor import VisionProcessor
from app.vision.rate_limit import FrameRateLimiter
from app.vision.roboflow_detector import load_roboflow_detector

STATIC = Path(__file__).parent / "static"


def load_detector():
    if CONFIG.detector_backend == "roboflow":
        return load_roboflow_detector(os.getenv("ROBOFLOW_API_KEY", ""), CONFIG.roboflow_model_id)
    from ultralytics import YOLO
    return BallDetector(YOLO(CONFIG.model_path))


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.detector = None
    application.state.model_error = None
    try:
        application.state.detector = await asyncio.to_thread(load_detector)
    except Exception as error:
        # Simulation remains usable if weights cannot be downloaded or loaded.
        application.state.model_error = str(error)
    yield


app = FastAPI(title=CONFIG.app_name, version="0.3.5", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def no_cache_development_assets(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    ready = app.state.detector is not None
    return {"app": "ready", "model": "ready" if ready else "unavailable",
            "live_vision": ready, "simulation": "ready",
            "detector": CONFIG.detector_backend,
            "model_name": (Path(CONFIG.model_path).name if CONFIG.detector_backend == "yolo"
                           else CONFIG.roboflow_model_id),
            "model_error": app.state.model_error}


@app.get("/api/config")
def config():
    return {"detector": CONFIG.detector_backend,
            "model_name": (Path(CONFIG.model_path).name if CONFIG.detector_backend == "yolo"
                           else CONFIG.roboflow_model_id),
            "confidence_threshold": CONFIG.confidence_threshold,
            "retention_confidence_threshold": CONFIG.retention_confidence_threshold,
            "target_acquisition_frames": CONFIG.target_acquisition_frames,
            "alignment_stable_ms": CONFIG.alignment_stable_ms,
            "model_input_size": CONFIG.model_input_size,
            "capture_width": CONFIG.capture_width,
            "jpeg_quality": CONFIG.jpeg_quality,
            "direction_threshold": CONFIG.direction_threshold,
            "direction_hysteresis": CONFIG.direction_hysteresis,
            "smoothing_alpha": CONFIG.smoothing_alpha,
            "stale_timeout_ms": CONFIG.stale_timeout_ms,
            "pulse_interval_ms": CONFIG.pulse_interval_ms,
            "maximum_frame_fps": CONFIG.maximum_frame_fps,
            "maximum_frame_bytes": CONFIG.maximum_frame_bytes,
            "maximum_frame_width": CONFIG.maximum_frame_width,
            "maximum_frame_height": CONFIG.maximum_frame_height}


@app.get("/api/sessions")
def sessions():
    raise HTTPException(status_code=501, detail="Session analytics arrive in milestone 7")


@app.websocket("/ws/vision")
async def vision(websocket: WebSocket):
    await websocket.accept()
    detector = app.state.detector
    if detector is None:
        await websocket.send_json({"error": "Live vision model is unavailable", "frame_id": None})
        await websocket.close(code=1013)
        return
    processor = VisionProcessor(detector)
    limiter = FrameRateLimiter(CONFIG.maximum_frame_fps)
    last_frame_id = -1
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            frame_id = None
            try:
                if message.get("text") is None:
                    raise FrameError("Send a JSON object with a base64 JPEG image")
                payload = json.loads(message["text"])
                if isinstance(payload, dict) and type(payload.get("frame_id")) is int:
                    frame_id = payload["frame_id"]
                if frame_id is None or frame_id < 0:
                    raise FrameError("frame_id must be a non-negative integer")
                if payload.get("mode") != "ball":
                    raise FrameError("Only ball mode is available for live vision")
                now_ms = monotonic() * 1000
                if frame_id is not None and frame_id <= last_frame_id:
                    await websocket.send_json({"frame_id": frame_id, "mode": "ball", "target": None,
                                               "status": "dropped", "reason": "duplicate_or_out_of_order",
                                               "next_frame_after_ms": round(limiter.remaining_ms(now_ms), 1)})
                    continue
                if limiter.remaining_ms(now_ms) > 0:
                    await websocket.send_json({"frame_id": frame_id, "mode": "ball", "target": None,
                                               "status": "throttled", "reason": "rate_limit",
                                               "next_frame_after_ms": round(limiter.remaining_ms(now_ms), 1)})
                    continue
                frame = await asyncio.to_thread(decode_frame, payload)
                limiter.admit(now_ms)
                last_frame_id = frame.frame_id
                result = await asyncio.to_thread(processor.process, frame)
                result["next_frame_after_ms"] = round(limiter.remaining_ms(monotonic() * 1000), 1)
                await websocket.send_json(result)
            except (json.JSONDecodeError, FrameError) as error:
                await websocket.send_json({"error": str(error), "frame_id": frame_id})
    except WebSocketDisconnect:
        pass
