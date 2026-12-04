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
2. Press **Start camera**, allow browser camera permission, and show a football to the webcam. A green box, confidence, direction, processing time, round-trip time, and frame rate should appear.
3. Move the ball left and right, then remove it from view. The direction should clear when no ball is detected. Press **Stop assistance** and verify the camera indicator turns off.

The browser sends at most one 640×360 JPEG frame per response over the local WebSocket. The backend caps input at 1.5 MB and 1280×720, limits processing to 8 FPS, and runs inference outside the async event loop. It does not save raw frames. Live directional **audio is not connected yet**; that is Milestone 4.

## Architecture now

`app/guidance/direction.py` defines clamped pan, the initial ±0.15 direction boundaries, exponential smoothing, hysteresis, confidence gating, and a 500 ms stale timeout. `app/static/js/guidance.js` implements the same rules for the simulator. The browser `AudioEngine` uses AudioContext, OscillatorNode, GainNode, and StereoPannerNode. It pulses at 400 ms by default and uses separate football, goal, alignment, and loss sounds. The backend loads one YOLO model at startup and identifies `sports ball` from the model's class mapping. `/api/health` reports readiness. `/api/sessions` returns 501 until session storage exists.

## Tests

```bash
python -m pytest -q
node --test tests/*.mjs
```

Automated tests mock the AI model. A separate local WebSocket check with the real model and a synthetic blank JPEG verifies the inference path. Manual device checks are required for webcam permission, detection of a physical ball, stereo routing, and perceived Bluetooth latency. Also check connection loss, mute, speech-only mode, background tab pausing, and Stop Assistance before supervised demonstration.

## Privacy and limitations

Simulation captures no images. Live vision sends JPEG frames only to the same-origin local server for in-memory processing; frames are not stored or uploaded to an external AI service. Future mobile camera use will require a trusted HTTPS certificate and WSS; do not expose the unauthenticated camera processing endpoint to the public internet. No obstacle detection or metric distance estimate is provided.

Ultralytics YOLO and its model weights have licensing terms that must be checked before commercial distribution. FastAPI and Uvicorn license information is available from their package metadata. The YOLO weights are downloaded locally at first launch and are not committed.

See [ROADMAP.md](ROADMAP.md) for milestones and [AGENTS.md](AGENTS.md) for project rules.
