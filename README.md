# BlindKick AI

An experimental, **supervised** football training assistant for blind and visually impaired athletes. The project now has a camera-free simulator with stereo cues and a laptop webcam path for local YOLO11 Nano sports-ball detection. Physical headphone routing and detection with a real ball still need manual verification. Goal markers, live audio guidance, coach workflow, analytics, and mobile HTTPS are roadmap work. The interface labels these features accordingly.

The simulator needs no camera, AI model, GPU, subscription, or external service. Audio uses the operating system's selected output; the browser cannot pair or control AirPods directly.

## Run

Use Python **3.11** and Node.js 20+ (Node is needed only for JavaScript tests). On macOS with Homebrew, install Python first if `python3.11` is missing:

```bash
brew install python@3.11
```

In macOS/Linux:

```bash
cd blindkick-ai
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

If `.venv` was created with another Python version, run `python3.11 -m venv --clear .venv` before activation. Use `python -m pip` after activation; a standalone `pip` command is not required. On Windows PowerShell, replace the activation command with `.venv\Scripts\Activate.ps1`.

Open `http://127.0.0.1:8000`. Keep the server bound to localhost. FastAPI serves the frontend from the same origin. The first live-vision startup downloads `yolo11n.pt` (about 5 MB) from the Ultralytics assets release. Later runs use the local file. If the download or model load fails, `/api/health` reports `model: unavailable` while Simulation remains usable. The model file is excluded from Git.

## Use the simulator

1. Select the operating system's stereo headphone output. For AirPods, pair them in Bluetooth settings and choose them as output. Verify the operating system uses stereo playback.
2. Open **Settings**, press **Start audio**, and test left, center, and right at a comfortable volume. The browser requires this user gesture before audio can play.
3. Open **Simulation**, press **Start assistance**, and move the ball or goal sliders. Toggle visibility or tracking loss to confirm directional cues stop. Use **Stop assistance** at any time.
4. Test volume, mute, pulse interval, optional speech, and speech-only guidance. Sound plays on the device running the browser.

Simulation values are synthetic. A centered goal means only that its simulated image position is centered. It does not confirm body orientation, a clear path, or shot success.

## Try live football detection

1. Use the laptop browser at `http://127.0.0.1:8000`. Open **Live assistant** and check that the model reports ready.
2. Press **Start camera**, allow browser camera permission, and show a football to the webcam in steady, even lighting. A green box, confidence, direction, processing time, round-trip time, and frame rates should appear after acquisition.
3. Hold the ball still for 20 seconds. Move it to the left edge, center, and right edge; the box and direction should match the unmirrored preview. A short missed detection shows a dashed **LAST SEEN** box with no fresh direction.
4. Remove the ball for over 500 ms. The current direction must clear, the state must become **TARGET LOST**, and the loss count must increase once. Put the ball back and check reacquisition.
5. In **Settings**, enable the developer debug panel. Check capture, sent, and processed FPS, dropped/throttled counts, candidate confidence, and detection age. Press **Stop assistance** and verify the camera indicator turns off.

The browser sends at most one JPEG frame per response over the local WebSocket. Capture is at most 640 pixels wide by default and preserves the webcam aspect ratio. The backend caps input at 1.5 MB and 1280×720, limits processing to 8 FPS, and runs inference outside the async event loop. Server responses tell the browser when the next frame is permitted; normal throttling is counted separately from errors and losses. It does not save raw frames. Live directional **audio is not connected yet**; that is Milestone 4.

Tracking acquires on one observation at confidence 0.40. A previously acquired ball can remain associated at confidence 0.25. A missing frame retains only a visibly dashed last-known box. A fresh direction is withheld until another detection arrives. After 500 ms without a detection, the backend emits a single target-loss event. Center alignment requires 300 ms of fresh, centered observations. These defaults are provisional until checked with real-ball footage. **Best ball candidate** shows the strongest raw sports-ball confidence even when no track is active; use it to distinguish thresholding from complete model misses.

If the old track expires on a frame containing a fresh ball detection, that detection starts a new track immediately. This prevents a valid intermittent detection from being discarded during reacquisition.

For local tuning, set `BLINDKICK_FPS`, `BLINDKICK_ACQUIRE_CONFIDENCE`, `BLINDKICK_RETAIN_CONFIDENCE`, `BLINDKICK_ACQUISITION_FRAMES`, `BLINDKICK_LOSS_MS`, `BLINDKICK_ALIGNMENT_MS`, `BLINDKICK_CAPTURE_WIDTH` (up to 1280), `BLINDKICK_MODEL_SIZE` (640 or 960), or `BLINDKICK_JPEG_QUALITY` (0.3–0.95) before starting Uvicorn. Example: `BLINDKICK_CAPTURE_WIDTH=960 BLINDKICK_MODEL_SIZE=960 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Keep the capture height within the 720-pixel server limit.

## Architecture now

`app/guidance/direction.py` defines clamped pan, the initial ±0.15 direction boundaries, exponential smoothing, hysteresis, confidence gating, and a 500 ms stale timeout. `app/static/js/guidance.js` implements the same rules for the simulator. The browser `AudioEngine` uses AudioContext, OscillatorNode, GainNode, and StereoPannerNode. It pulses at 400 ms by default and uses separate football, goal, alignment, and loss sounds. The backend loads one YOLO model at startup and identifies `sports ball` from the model's class mapping. `/api/health` reports readiness. `/api/sessions` returns 501 until session storage exists.

## Tests

```bash
python -m pytest -q
node --test tests/*.mjs
```

Automated tests mock the AI model. A separate local WebSocket check with the real model and a synthetic blank JPEG verifies the inference path. Manual device checks are required for webcam permission, detection of a physical ball, stereo routing, and perceived Bluetooth latency. Also check connection loss, mute, speech-only mode, background tab pausing, and Stop Assistance before supervised demonstration.

To compare confidence, capture resolution, JPEG quality, and YOLO input size on your **own local video** or an image directory without storing processed frames:

```bash
python scripts/benchmark_vision.py /path/to/ball-video.mov --frames 30 --device cpu
```

The script reports detection frequency and median/p95 inference time. Detection frequency is not recall unless every evaluated frame is known to contain the ball. A `synthetic` source is available for timing checks only. On the current Mac, a synthetic blank-frame check measured about 15 ms median for 640 YOLO input and 26 ms for 960 on CPU; MPS was unavailable in this Python installation. These figures do not establish ball-detection accuracy.

A local 20-frame WebSocket run with blank JPEGs and server-directed pacing measured 17.4 ms median processing time, 18.6 ms steady median round-trip time, and 7.32 steady frames per second. An intentionally early frame returned `throttled`, not an error. The first inference may be slower because it warms the model. Real-ball detection stability must still be measured with the webcam.

## Privacy and limitations

Simulation captures no images. Live vision sends JPEG frames only to the same-origin local server for in-memory processing; frames are not stored or uploaded to an external AI service. Future mobile camera use will require a trusted HTTPS certificate and WSS; do not expose the unauthenticated camera processing endpoint to the public internet. No obstacle detection or metric distance estimate is provided.

Ultralytics YOLO and its model weights have licensing terms that must be checked before commercial distribution. FastAPI and Uvicorn license information is available from their package metadata. The YOLO weights are downloaded locally at first launch and are not committed.

See [ROADMAP.md](ROADMAP.md) for milestones and [AGENTS.md](AGENTS.md) for project rules.
