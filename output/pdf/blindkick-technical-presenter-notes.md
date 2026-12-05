# BlindKick AI technical presenter notes

Use the first seven slides for the three-minute presentation. Slides 8-16 are reference material for questions. Keep the live demo optional: a failed connection or missed ball must not consume the full talk. The earlier two-page PDF remains a quick handout; the 16-slide PDF is the full technical presentation.

## The three-minute talk

| Time | Slide | What to say or show |
| --- | --- | --- |
| 0:00-0:25 | 1-2 | "BlindKick is a supervised training prototype for blind and visually impaired football players. It converts the camera's horizontal position of a ball or marked goal into stereo sound. It does not navigate a player or decide whether a shot is safe." Show the three operating modes. |
| 0:25-0:55 | 3 | "The browser captures a JPEG and sends one frame at a time over a same-origin WebSocket. FastAPI checks the message and runs a shared YOLO sports-ball model plus OpenCV ArUco marker detection. Tracking state is separate for each connection. The browser produces the sound." Trace the arrows. |
| 0:55-1:25 | 4 | "Each response carries the frame ID, detections and timing. We accept the direction only when the target is fresh. If the response is late or the camera or connection stops, the sound stops. We deliberately favor silence over an old direction." Point to the final age check. |
| 1:25-2:05 | 5 | Play the ball and goal test sounds. "The football uses a softer two-note cue. A larger image of the ball makes it pulse faster and slightly higher, but that is not distance in metres. The goal uses three descending beeps. Each target has its own left/right stereo pan; Aim Assist alternates the cues. A centered goal gets a separate chime." |
| 2:05-2:40 | 6 | "We compared Nano and Small on the same 369 samples from four clips of one patterned football. Fresh-track share increased from 71.3% to 88.6%, while median inference rose from 15.8 to 50.5 milliseconds. This is offline track availability, not measured recall or precision." |
| 2:40-3:00 | 7 | "The core system works in code and automated tests. The main open work is a complete iPhone/AirPods run with a real ball and goalpost markers, plus labeled footage for accuracy. The cloud setup is only a preview." Then stop. |

### If you demonstrate live

Prepare the local HTTPS server with the measured YOLO11 Small / 960 football profile, the iPhone, AirPods, a football and two printed markers. Confirm `/api/health` reports live vision ready. In Settings, test ball and goal cues at a comfortable volume. In Live assistant, show the ball at left, center and right. Show both markers, enter Aim Assist, remove one target, then press Stop assistance. Confirm silence after losing all targets or pressing Stop. If the camera is unstable, immediately switch to Simulation and say that its positions are synthetic. Do not describe the simulator as live detection.

## Architecture explained

### Browser capture and transport

The browser requests the camera after a user action, draws video to a canvas and JPEG-encodes it. The WebSocket message contains the frame ID, mode, base64 JPEG and optional session ID and capture timestamp. The client permits only one unacknowledged frame. The default configuration limits the server to eight frames per second, JPEGs to 1.5 MB and decoded dimensions to 1280 by 1280 pixels. Duplicate or early frames receive a dropped or throttled response rather than an invented detection. HTTPS is required for phone camera access; the local iPhone setup uses WSS.

### Ball detection and tracking

YOLO11 is used for the COCO sports-ball class. The default profile is Nano at 640 input; the explicit local football profile uses Small at 960 input. The model emits candidates starting at 0.15 confidence. A strong 0.40 candidate can establish a track; a previously acquired track can retain an associated candidate at 0.25. Association uses box overlap or nearby centers, then direction smoothing and hysteresis reduce left/right jitter. A missing detection can leave a dashed last-seen box for visual context, but no sound. After 500 ms without fresh evidence, the track expires. A stable centered indication takes 300 ms. These thresholds trade availability against false guidance; they are not a calibrated probability of safety.

### Goal detection and Aim Assist

OpenCV detects `DICT_4X4_50` ArUco IDs 0 and 1 by default. Both markers must be visible and in left-to-right order. Their image centers define the goal midpoint. The app does not reconstruct 3D goal position, physical orientation or distance. In Aim Assist, ball and goal detection run on the same frame and keep independent tracks. If the ball disappears, goal guidance can continue; if a marker disappears, football guidance can continue. Goal direction itself requires both markers.

### Audio and failure handling

Browser Web Audio creates oscillators, gain envelopes and stereo panners. The ball cue is a soft two-note pulse; the goal cue is three short higher-pitched descending beeps. Aim Assist schedules them without overlap. A centered goal plays one separate chime per centered episode. The apparent ball size affects pulse rate and pitch, not volume, and cannot measure distance. The browser cannot connect AirPods itself; the user selects them in the operating system. Stop assistance, camera loss, tab hiding, connection loss, target loss and stale responses silence directional guidance. Speech-only and mute options exist but still require manual device verification.

### Analytics and privacy

The local server stores processed-frame metadata in SQLite: timestamps, mode, confidence, tracking state, timing and explicit manual attempt events through the API. It does not store raw camera frames by default. A bounded asynchronous queue moves SQLite writes off the vision response path; a full queue reports that metadata was skipped. Simulation is excluded from live analytics. The Coach tab was removed from the current interface, so manual shot outcomes are currently API-only. On Vercel, local `/tmp` SQLite is temporary and not shared reliably across instances, so cloud analytics are not durable.

## Evidence and how to phrase it

The 369-frame comparison sampled four local videos of one patterned indoor football at about eight frames per second. It replayed resized and JPEG-encoded frames through the model and tracker. Nano / 640 yielded 69.7% frames with a candidate at or above 0.40, 71.3% fresh-track share, 12.5 target losses per minute and 15.8 ms median inference. Small / 960 yielded 87.3% candidate share, 88.6% fresh-track share, 2.8 target losses per minute and 50.5 ms median inference. The Small profile used larger JPEGs (89.2 KB median versus 47.8 KB). The sample has no independent ground-truth boxes or useful no-ball set. Therefore do not call candidate share or fresh-track share "accuracy," "recall," or "precision." The comparison does not measure live iPhone FPS, Bluetooth latency or field safety.

A separate warmed 30-frame WebSocket replay measured a small round-trip difference after metadata writes moved to a queue: 39.4 ms median with analytics in the earlier inline-write version, 34.6 ms in the queued version. Different runs may have CPU variability. The justified engineering claim is that the current response path no longer waits for each SQLite write. This local replay excludes camera capture, Wi-Fi, display and sound.

At the last full test run, 50 Python and 49 JavaScript tests passed. They cover direction boundaries, tracking, goal detection, marker generation, WebSocket behavior, audio, mobile preview mapping, sessions and safety stop behavior. Automated mocks and synthetic frames do not establish real-world recall or perceived AirPods direction.

## Mistakes and fixes to explain honestly

1. **Roboflow access and model fit.** The optional soccerball model initially produced 401 access failures and was reported to work worse in the first live comparison. We kept local YOLO as the default. We have not proved Roboflow is universally worse; that first comparison lacked a controlled labeled test.
2. **Candidate versus guidance.** A visible 40%+ candidate was not always accepted by the tracker. Diagnostics now separate model candidate confidence, selected target, association rejection and watchdog state. A high candidate score alone does not mean valid audio guidance.
3. **Portrait preview alignment.** Camera preview dimensions, processed JPEG coordinates and overlay CSS dimensions differed on mobile. We now map boxes from decoded JPEG coordinates through the preview's contain scale and offsets. A physical portrait and landscape retest remains open.
4. **Stale iPhone frames.** One debug report showed 17 of 26 frames beyond the 500 ms freshness limit, some near 1,000 ms of age, at about 2.3 processed frames per second. The displayed server round trip was only 27 ms on one frame, so server inference alone cannot explain the whole gap. We restored immediate JPEG encoding from a later asynchronous path and added capture, encode, schedule, network and watchdog timing. This was a targeted rollback, not a proof of root cause for every delayed frame.
5. **Session writes on the response path.** SQLite used to add latency directly to each result. A bounded metadata queue now decouples writes. It preserves safety behavior if analytics fails, while making skipped writes visible.
6. **Presentation focus.** The Coach tab and its controls were removed because they distracted from the core ball, goal and audio demonstration. The supervised-use requirement remains; no camera result authorizes movement or a shot.

## Limits and next experiments

- Run a 60-second stationary-ball iPhone session with the intended Small / 960 profile and export the metadata log. Record capture FPS, processed FPS, frame age, round trip, watchdog count, missed candidates and accepted tracks. Repeat with slow motion, partial obstruction, full removal and reintroduction.
- Independently label ball and no-ball frames from varied scenes. Measure recall, precision, false-positive rate, box IoU and left/center/right accuracy before claiming detection quality. The proposed 95% stationary and 90% slowly moving recall targets remain unverified.
- Test marker placement on real goalposts and AirPods pan on the actual device with a guide. Verify camera orientation, frame boxes, mute, speech-only and Stop behavior.
- Keep Vercel as a technical preview until the large-function build, WebSocket latency, authentication, deployment protection, cloud-processing disclosure and durable session database are verified. A cloud deployment changes where camera frames are sent; the current local-processing UI copy would need to reflect that.
- Review Ultralytics model licensing before commercial distribution.

## Two-minute Q&A answers

**How accurate is it?** "Our measured result is 88.6% offline fresh-track share on 369 samples from one ball. We cannot yet state recall or precision. We need labeled positive and negative footage."

**Why YOLO and ArUco?** "The ball varies in position and appearance, so object detection supplies candidates. The goalposts carry known printed IDs, so markers give explicit left and right references. Both still require fresh observations."

**Why does guidance sometimes stop even when a ball appears on screen?** "A camera preview is ahead of the processed response. A candidate may be below the tracker threshold, fail association, or arrive too late. We stop audio after 500 ms because an old direction can be misleading."

**Does the sound tell the player how far away the ball is?** "No. The larger image makes the cue faster and slightly higher, but zoom, camera angle and ball size affect image size. It is only a relative cue."

**Can it replace a coach or guide?** "No. It does not detect obstacles, body alignment or shot safety. Training remains supervised."

**Is it hosted?** "A Vercel preview configuration is in Git, but a live deployment has not been validated. Cloud analytics need durable storage and camera-data disclosure before release."

## Source map

- Product and measured results: [README.md](../../README.md), [ROADMAP.md](../../ROADMAP.md).
- Server and WebSocket: [app/main.py](../../app/main.py), [app/config.py](../../app/config.py), [app/vision/frames.py](../../app/vision/frames.py).
- Ball and goal logic: [app/vision/ball_detector.py](../../app/vision/ball_detector.py), [app/vision/tracker.py](../../app/vision/tracker.py), [app/vision/goal_detector.py](../../app/vision/goal_detector.py), [app/vision/processor.py](../../app/vision/processor.py).
- Browser pipeline: [app/static/js/camera.js](../../app/static/js/camera.js), [app/static/js/websocket.js](../../app/static/js/websocket.js), [app/static/js/live.js](../../app/static/js/live.js), [app/static/js/audio.js](../../app/static/js/audio.js).
- Tests: [tests/](../../tests/).
