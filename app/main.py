"""Single-origin application with local, rate-limited vision inference."""

import asyncio
import json
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic, time
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from app.config import CONFIG
from app.vision.ball_detector import BallDetector
from app.vision.frames import FrameError, decode_frame
from app.vision.processor import VisionProcessor
from app.vision.rate_limit import FrameRateLimiter
from app.vision.roboflow_detector import load_roboflow_detector
from app.sessions import SessionFinished, SessionNotFound, SessionStore
from app.session_recorder import SessionRecorder
from scripts.generate_markers import marker_svg

STATIC = Path(__file__).parent / "static"
STORE = SessionStore(CONFIG.database_path)


class AttemptEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["attempt"]
    outcome: Literal["success", "miss"]


def load_detector():
    if CONFIG.detector_backend == "roboflow":
        return load_roboflow_detector(os.getenv("ROBOFLOW_API_KEY", ""), CONFIG.roboflow_model_id)
    from ultralytics import YOLO
    return BallDetector(YOLO(CONFIG.model_path))


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.recorder = SessionRecorder(STORE)
    application.state.recorder.start()
    application.state.detector = None
    application.state.model_error = None
    try:
        application.state.detector = await asyncio.to_thread(load_detector)
    except Exception as error:
        # Simulation remains usable if weights cannot be downloaded or loaded.
        application.state.model_error = str(error)
    try:
        yield
    finally:
        await application.state.recorder.close()


app = FastAPI(title=CONFIG.app_name, version="0.7.0", lifespan=lifespan)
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
            "live_vision": ready, "goal_vision": True, "simulation": "ready",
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
            "model_candidate_floor": CONFIG.model_candidate_floor,
            "target_acquisition_frames": CONFIG.target_acquisition_frames,
            "alignment_stable_ms": CONFIG.alignment_stable_ms,
            "model_input_size": CONFIG.model_input_size,
            "capture_width": CONFIG.capture_width,
            "capture_height": CONFIG.capture_height,
            "jpeg_quality": CONFIG.jpeg_quality,
            "direction_threshold": CONFIG.direction_threshold,
            "direction_hysteresis": CONFIG.direction_hysteresis,
            "smoothing_alpha": CONFIG.smoothing_alpha,
            "stale_timeout_ms": CONFIG.stale_timeout_ms,
            "pulse_interval_ms": CONFIG.pulse_interval_ms,
            "maximum_frame_fps": CONFIG.maximum_frame_fps,
            "maximum_frame_bytes": CONFIG.maximum_frame_bytes,
            "maximum_frame_width": CONFIG.maximum_frame_width,
            "maximum_frame_height": CONFIG.maximum_frame_height,
            "goal_marker_dictionary": "DICT_4X4_50",
            "goal_left_marker_id": CONFIG.goal_left_marker_id,
            "goal_right_marker_id": CONFIG.goal_right_marker_id}


@app.get("/api/sessions")
def sessions(limit: int = 50):
    return {"sessions": STORE.list(limit)}


@app.post("/api/sessions", status_code=201)
def create_session():
    return STORE.create()


@app.get("/api/sessions/{session_id}")
def session_detail(session_id: str):
    try:
        return STORE.get(session_id)
    except SessionNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/sessions/{session_id}/events")
def record_session_event(session_id: str, event: AttemptEvent):
    try:
        return STORE.record_attempt(session_id, event.outcome)
    except SessionNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/sessions/{session_id}/finish")
async def finish_session(session_id: str):
    try:
        await app.state.recorder.flush()
        return await asyncio.to_thread(STORE.finish, session_id)
    except SessionNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/api/goal-marker/{side}.svg")
def goal_marker(side: str):
    ids = {"left": CONFIG.goal_left_marker_id, "right": CONFIG.goal_right_marker_id}
    if side not in ids:
        raise HTTPException(status_code=404, detail="Use left or right goal marker")
    return Response(marker_svg(ids[side], side), media_type="image/svg+xml",
                    headers={"Content-Disposition": f'inline; filename="goal_{side}_{ids[side]}.svg"'})


@app.websocket("/ws/vision")
async def vision(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if origin:
        scheme = "https" if websocket.scope.get("scheme") == "wss" else "http"
        expected = f"{scheme}://{websocket.headers.get('host')}"
        if origin != expected:
            await websocket.close(code=1008)
            return
    await websocket.accept()
    detector = app.state.detector
    processor = VisionProcessor(detector)
    limiter = FrameRateLimiter(CONFIG.maximum_frame_fps)
    last_frame_id = -1
    bound_session_id = None
    session_recorded = False
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            received_at = monotonic()
            received_epoch_ms = int(time() * 1000)
            frame_id = None
            try:
                if message.get("text") is None:
                    raise FrameError("Send a JSON object with a base64 JPEG image")
                payload = json.loads(message["text"])
                if not isinstance(payload, dict):
                    raise FrameError("Frame must be a JSON object")
                if type(payload.get("frame_id")) is int:
                    frame_id = payload["frame_id"]
                if frame_id is None or frame_id < 0:
                    raise FrameError("frame_id must be a non-negative integer")
                mode = payload.get("mode")
                if mode not in {"ball", "goal", "aim"}:
                    raise FrameError("mode must be ball, goal, or aim")
                session_id = payload.get("session_id")
                if session_id is not None:
                    if (not isinstance(session_id, str) or len(session_id) != 32 or
                            any(character not in "0123456789abcdef" for character in session_id)):
                        raise FrameError("session_id must be a 32-character hexadecimal ID")
                    if bound_session_id is not None and session_id != bound_session_id:
                        raise FrameError("Cannot switch sessions within one vision connection")
                    bound_session_id = session_id
                if mode in {"ball", "aim"} and detector is None:
                    raise FrameError("Live ball model is unavailable")
                now_ms = monotonic() * 1000
                if frame_id is not None and frame_id <= last_frame_id:
                    await websocket.send_json({"frame_id": frame_id, "mode": mode, "target": None,
                                               "status": "dropped", "reason": "duplicate_or_out_of_order",
                                               "next_frame_after_ms": round(limiter.remaining_ms(now_ms), 1)})
                    continue
                if limiter.remaining_ms(now_ms) > 0:
                    await websocket.send_json({"frame_id": frame_id, "mode": mode, "target": None,
                                               "status": "throttled", "reason": "rate_limit",
                                               "next_frame_after_ms": round(limiter.remaining_ms(now_ms), 1)})
                    continue
                decode_started = monotonic()
                frame = await asyncio.to_thread(decode_frame, payload)
                decode_ms = (monotonic() - decode_started) * 1000
                limiter.admit(now_ms)
                last_frame_id = frame.frame_id
                result = await asyncio.to_thread(processor.process, frame)
                result["received_at_ms"] = received_epoch_ms
                if bound_session_id is not None:
                    if app.state.recorder.submit(bound_session_id, result):
                        session_recorded = True
                    else:
                        result["session_recording_error"] = "Session metadata queue full; some analytics frames were skipped"
                result["decode_ms"] = round(decode_ms, 1)
                result["storage_ms"] = app.state.recorder.last_write_ms
                result["storage_queue_depth"] = app.state.recorder.queue.qsize()
                result["storage_errors"] = app.state.recorder.errors
                if bound_session_id is not None and app.state.recorder.errors:
                    result["session_recording_error"] = "Some session metadata could not be saved"
                result["server_elapsed_ms"] = round((monotonic() - received_at) * 1000, 1)
                result["next_frame_after_ms"] = round(limiter.remaining_ms(monotonic() * 1000), 1)
                await websocket.send_json(result)
            except (json.JSONDecodeError, FrameError) as error:
                await websocket.send_json({"error": str(error), "frame_id": frame_id})
    except WebSocketDisconnect:
        pass
    finally:
        if bound_session_id is not None and session_recorded:
            try:
                await app.state.recorder.flush()
                await asyncio.to_thread(STORE.finish, bound_session_id)
            except (SessionNotFound, sqlite3.Error):
                pass
