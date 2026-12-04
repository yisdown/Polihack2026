"""Single-origin application with local, rate-limited vision inference."""

import asyncio
import json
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

STATIC = Path(__file__).parent / "static"


def load_detector():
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


app = FastAPI(title=CONFIG.app_name, version="0.3.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    ready = app.state.detector is not None
    return {"app": "ready", "model": "ready" if ready else "unavailable",
            "live_vision": ready, "simulation": "ready",
            "model_error": app.state.model_error}


@app.get("/api/config")
def config():
    return {"confidence_threshold": CONFIG.confidence_threshold,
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
    last_processed = 0.0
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
                now = monotonic()
                if now - last_processed < 1 / CONFIG.maximum_frame_fps:
                    raise FrameError("Frame rate limit exceeded")
                frame = await asyncio.to_thread(decode_frame, payload)
                last_processed = now
                result = await asyncio.to_thread(processor.process, frame)
                await websocket.send_json(result)
            except (json.JSONDecodeError, FrameError) as error:
                await websocket.send_json({"error": str(error), "frame_id": frame_id})
    except WebSocketDisconnect:
        pass
