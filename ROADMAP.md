# BlindKick AI roadmap

- [x] Milestone 1: repository layout, configuration, documentation, FastAPI skeleton.
- [ ] Milestone 2: camera-free simulator, direction logic, stereo audio controls, automated tests implemented; manual headphone routing check pending.
- [ ] Milestone 3: webcam JPEG capture, WebSocket transport, local YOLO11 Nano detection, optional local Roboflow soccerball detector, and stability fixes implemented; real-ball camera acceptance check pending.
- [ ] Milestone 4: tracking, temporal safety states, and live audio integration implemented; manual headphone and real-ball checks pending.
- [ ] Milestone 5: ArUco marker generation, goal detection, and aim assistance implemented; printed marker and physical goal checks pending.
- [ ] Milestone 6: supervised training state machine, accessible coach controls.
- [ ] Milestone 7: SQLite sessions and measured analytics.
- [ ] Milestone 8: trusted local HTTPS and iPhone Safari verification.
- [ ] Milestone 9: integration, performance, accessibility, and device testing.
- [ ] Milestone 10: hackathon demonstration and technical presentation.

## Milestone 2 acceptance

- Simulator runs without camera, model, or server once the static page is loaded.
- Left, center, and right cues can be tested after a user starts audio.
- Missing, low-confidence, and stale targets produce no directional guidance.
- Simulation is unmistakably labeled and never recorded as live detection.

## Milestone 3 acceptance

- Python tests and JavaScript tests pass.
- Real YOLO11 Nano weights load locally and process a synthetic JPEG through the WebSocket.
- Laptop webcam permission, preview, and bounding boxes need manual verification with a physical sports ball.
- [x] Normal frame throttling returns retry timing without an ERROR or a target-loss event.
- [x] Tracking tolerates short misses, requires stable alignment, and emits one genuine loss event.
- [ ] Stationary football and volleyball checks in good lighting; left/center/right box and direction checks.
- [ ] Confirm effective FPS, detected-frame rate, and confidence using real ball footage.
- [ ] Quantify local YOLO and Roboflow soccerball detection on the same football clip; the first live Roboflow check was reported worse than the YOLO baseline.
- [ ] Compare YOLO11n and YOLO26n on the same locally recorded football clip; if both miss, label separate webcam clips and fine-tune a one-class model.

## Milestone 4 acceptance

- [x] Fresh tracked ball detections drive live stereo direction; retained boxes and stale responses have no directional cue.
- [x] A stable camera-centered ball triggers one confirmation on entry; genuine target loss triggers a loss cue.
- [x] Stop assistance, camera loss, tab changes, and stale detection silence directional audio.
- [x] Automated JavaScript and Python tests pass.
- [ ] Verify left, center, right, loss, mute, speech-only mode, and Stop assistance with stereo headphones and a physical ball under coach supervision.

## Milestone 5 acceptance

- [x] Generate printable A4 DICT_4X4_50 markers for configurable left and right IDs (default 0 and 1).
- [x] Goal and aim modes require both correctly ordered markers in a fresh camera frame before providing direction.
- [x] Aim confirmation requires a stable goal midpoint within the camera's center zone; missing or stale markers stop direction.
- [x] Automated detection, WebSocket, marker generation, and frontend audio tests pass.
- [ ] Verify printed markers on real goalposts, left/center/right cues, one-marker loss, and headphone routing under coach supervision.
