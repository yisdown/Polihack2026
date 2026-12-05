# BlindKick AI roadmap

- [x] Milestone 1: repository layout, configuration, documentation, FastAPI skeleton.
- [ ] Milestone 2: camera-free simulator, direction logic, stereo audio controls, automated tests implemented; manual headphone routing check pending.
- [ ] Milestone 3: webcam JPEG capture, WebSocket transport, local YOLO11 Nano detection, optional local Roboflow soccerball detector, and stability fixes implemented; real-ball camera acceptance check pending.
- [ ] Milestone 4: tracking, temporal safety states, and live audio integration implemented; manual headphone and real-ball checks pending.
- [ ] Milestone 5: ArUco marker generation, goal detection, and aim assistance implemented; printed marker and physical goal checks pending.
- [ ] Milestone 6: supervised training state machine and accessible coach controls implemented; manual coach usability check pending.
- [ ] Milestone 7: SQLite live sessions and measured analytics implemented; manual browser acceptance check pending.
- [ ] Milestone 8: local HTTPS launcher and iPhone camera connection reported working; mobile preview and overlay correction implemented, physical retest pending.
- [ ] Milestone 9: real-football reliability diagnostics and offline model comparison implemented; labeled accuracy and live iPhone acceptance pending.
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
- [x] Ball guidance uses a softer two-note cue whose pulse rate and pitch change with fresh apparent ball size while retaining stereo direction. This is a relative image cue, not distance in metres; lost or stale positions remain silent.
- [ ] Verify left, center, right, loss, mute, speech-only mode, and Stop assistance with stereo headphones and a physical ball under coach supervision.

## Milestone 5 acceptance

- [x] Generate printable A4 DICT_4X4_50 markers for configurable left and right IDs (default 0 and 1).
- [x] Goal and aim modes require both correctly ordered markers in a fresh camera frame before providing direction.
- [x] Aim confirmation requires a stable goal midpoint within the camera's center zone; missing or stale markers stop direction.
- [x] Aim assist runs ball and goal detection together and displays both tracks; ball and goal audio alternate without overlap, and either cue continues when only its own target remains fresh.
- [x] Goal sound uses three short descending, panned beeps; a centered goal plays one distinct confirmation chime per centered episode. Settings offers separate ball and goal sound tests.
- [x] Automated detection, WebSocket, marker generation, and frontend audio tests pass.
- [x] User reported that the printed markers are detected and tracked in the local setup.
- [ ] Verify printed markers on real goalposts, left/center/right cues, one-marker loss, and headphone routing under coach supervision.

## Milestone 6 acceptance

- [x] Human-controlled stages follow IDLE → FIND_BALL → BALL_ALIGNED → FIND_GOAL → GOAL_ALIGNED → AWAIT_COACH_CONFIRMATION → RECORD_ATTEMPT → RESET.
- [x] A coach or guide must be marked present; readiness confirmation is required before recording a manual success or miss.
- [x] Coach controls and live-view stage controls are keyboard-accessible and labeled; camera detections never advance stages automatically.
- [x] Manual attempt counts are labeled as browser-only until Milestone 7 storage exists.
- [x] Automated training-flow and existing app tests pass.
- [ ] Verify the stage controls and shot recording with a coach using the live camera and accessible controls.

## Milestone 7 acceptance

- [x] Local SQLite sessions record processed-frame metadata, mode changes, and explicit manual shot outcomes; raw camera frames are never saved.
- [x] Session creation, event, finish, list, and detail APIs are available on localhost.
- [x] Analytics shows measured duration, frame availability, acquisition and alignment time, confidence, losses, processing latency, and manual shot accuracy.
- [x] Missing measurements display as unavailable, and simulation is excluded from live analytics.
- [x] Automated session, API, WebSocket, and frontend tests pass.
- [ ] Verify a real camera session appears in Analytics after Stop assistance and remains after server restart.

## Milestone 8 acceptance

- [x] HTTPS launcher defaults to localhost and requires an explicit `--lan` flag for private-network access.
- [x] The app prefers the rear camera, allows a front-camera choice, reports the actual facing mode when available, and explains insecure-context failures.
- [x] HTTPS pages use WSS for live vision; cross-origin browser WebSocket connections are rejected.
- [x] Document mkcert setup, iPhone certificate trust, same-Wi-Fi access, and private-network limits.
- [x] Automated Python and JavaScript tests pass.
- [ ] Install and trust the local certificate on an iPhone, then verify Safari camera permission, rear/front selection, detection boxes, WSS, audio cues, and Stop assistance with a coach or guide.
- [x] Correct portrait preview aspect ratio, map decoded-frame boxes through contain offsets, and add exact-frame diagnostic view.
- [x] Preserve frame IDs and capture timing, draw fresh raw ball boxes, and test portrait/landscape mapping and image-space direction.
- [ ] Retest the corrected preview and box alignment on iPhone Safari in portrait and landscape, Mac Safari, and Chrome; verify both cameras, audio direction, and Stop assistance with a physical ball.

## Milestone 9 football reliability acceptance

- [x] Inspect recent local-session metadata: iPhone processed-frame gaps are often 260–300 ms and sometimes exceed 500 ms, while server vision processing is about 31 ms median; classify camera/network gaps separately from model misses.
- [x] Replay four consented local football videos upright at about 8 FPS without saving frames; compare YOLO11 Nano and Small on 369 samples. Fresh-track share rose from 71.3% to 88.6%, and offline target losses fell from 12.5 to 2.8 per minute with the Small / 960 profile.
- [x] Keep YOLO11 Nano as the default; expose an explicit Small / 960 HTTPS football profile, candidate rejection reasons, conservative low-confidence recovery, stage timings, and optional metadata-only diagnostic export.
- [x] Preserve one frame in flight, 500 ms directional-audio freshness limit, and silence on missed, delayed, or lost targets.
- [ ] Verify profile on iPhone Safari with a physical football: source resolution, actual processed FPS, frame gaps, round-trip latency, box layers, left/center/right cues, obstruction, and Stop assistance.
- [ ] Independently label ball and no-ball frames from varied scenes; measure recall, precision, false-positive rate, IoU, direction accuracy, and the proposed 95% stationary / 90% slowly moving recall targets. Current clips are one patterned indoor ball only.
- [ ] Compare live end-to-end latency and false positives before changing the default model or considering fine-tuning or a controlled-training fallback.
- [x] Run paired standalone YOLO and `VisionProcessor` replay on the same 369 samples. YOLO11 Small produced no model candidate on 36 frames; 2 further candidates were below retention and 4 mismatched the track. Preserve per-frame metadata with `--frame-log`.
- [x] Move SQLite writes behind a bounded asynchronous queue and flush on session finish. A warmed 30-frame WebSocket replay measured median round trip 38.3/39.4 ms without/with analytics on the inline-write commit versus 34.3/34.6 ms on the queued-write commit. All enabled frames were stored; this excludes iPhone capture and Wi-Fi, and the between-run difference may reflect CPU variability.
- [x] Reuse camera canvas dimensions, use asynchronous JPEG encoding where supported, and record draw, encode, scheduling, watchdog, and storage timing. Preserve last candidate confidence when guidance stops and provide a metadata-only log analyzer.
- [ ] Obtain the 27-second iPhone recording as an actual local video file and the 60-second exported diagnostics JSON. Classify live interruptions by model misses, capture/encoding gaps, network response gaps, scheduler drift, and watchdog triggers.
- [ ] Assess CSRT or optical-flow tracking on labeled ball, obstruction, removal, and no-ball clips before allowing image-based tracking to drive guidance. Do not equate retained coordinates with current observations.
- [x] Record server frame-receive time and candidate rejection metadata in new sessions. Previous asynchronous SQLite event times cannot identify camera or network gaps; the new fields separate receive gaps from storage delays without saving images.
- [ ] Use a new iPhone session to determine whether the 40%+ visible candidates are rejected by association or suppressed by frame age/watchdog before changing the tracker or capture protocol.
- [x] Inspect the user's iPhone debug excerpt: 17/26 frames exceeded the 500 ms freshness limit at about 1,000 ms age, with 2.3 processed FPS; the shown setup was YOLO26n at 640 input, not the measured Small / 960 football profile. Restore immediate JPEG encoding and make the football profile explicitly select YOLO.
- [ ] Retest the updated capture path and intended YOLO11s / 960 profile on iPhone; compare per-frame capture/encode, round trip, receive gaps, and rejection reasons before assigning remaining model or tracker failures.
- [x] Add an optional 720-pixel capture trial for bandwidth testing. On the same 369 offline frames with YOLO11s / 960 input, JPEG median fell from 89.2 KB to 47.8 KB, but fresh-track share fell from 88.6% to 87.3%; live A/B testing is still required.
