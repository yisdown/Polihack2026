# Rulare și utilizare BlindKick AI

Instrucțiunile detaliate pentru laptop, iPhone, simulare, detecție live și sesiuni. [Înapoi la prezentarea proiectului](../README.md).

## Run

Use Python **3.11** and Node.js 20+ (Node is needed only for JavaScript tests). On macOS with Homebrew, install Python first if `python3.11` is missing:

```bash
brew install python@3.11
```

Din rădăcina repository-ului (directorul care conține `app/`), pe macOS/Linux:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

If `.venv` was created with another Python version, run `python3.11 -m venv --clear .venv` before activation. Use `python -m pip` after activation; a standalone `pip` command is not required. On Windows PowerShell, replace the activation command with `.venv\Scripts\Activate.ps1`.

Open `http://127.0.0.1:8000`. Keep the server bound to localhost. FastAPI serves the frontend from the same origin. The first live-vision startup downloads `yolo11n.pt` (about 5 MB) from the Ultralytics assets release. Later runs use the local file. If the download or model load fails, `/api/health` reports `model: unavailable` while Simulation remains usable. The model file is excluded from Git.

## Try on an iPhone over local HTTPS

An iPhone cannot use the Mac's `http://127.0.0.1` address. Its camera needs a [secure browser context](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts), so use a trusted HTTPS certificate for the Mac's private Wi-Fi address. The Mac and iPhone must be on the same trusted private network. Do not forward the server port through a router or expose this unauthenticated app to the public internet.

1. On the Mac, install [mkcert](https://github.com/FiloSottile/mkcert#installation) and its local certificate authority. Find the Mac's Wi-Fi IP address (replace `en0` if your Wi-Fi interface uses another name), and create a server certificate for that exact address:

   ```zsh
   brew install mkcert
   mkcert -install
   BLINDKICK_MAC_IP="$(ipconfig getifaddr en0)"
   echo "$BLINDKICK_MAC_IP"
   mkdir -p certs
   mkcert -cert-file certs/blindkick.pem -key-file certs/blindkick-key.pem "$BLINDKICK_MAC_IP" localhost 127.0.0.1
   ```

   Run these commands from the repository root. If the IP address is blank, find the active Wi-Fi interface in macOS Network settings before generating the certificate. If the IP changes later, generate a new certificate containing the new IP. The `certs/` folder and server key are excluded from Git.

2. Run the server from the activated Python virtual environment:

   ```zsh
   python scripts/run_https.py --cert certs/blindkick.pem --key certs/blindkick-key.pem --lan
   ```

   If you generated `certs/` from the parent `Polihack2026-1` directory, stay there and run `python blindkick-ai/scripts/run_https.py --cert certs/blindkick.pem --key certs/blindkick-key.pem --lan` instead. `--lan` explicitly opens port 8443 on the Mac's network interfaces. Without it, the HTTPS launcher listens only on `127.0.0.1`. If macOS asks about incoming connections, allow them only on your trusted private network.

3. On the Mac, run `mkcert -CAROOT`. AirDrop **only** the `rootCA.pem` file from that directory to the iPhone. Install the profile on the iPhone, then enable full trust in **Settings → General → About → Certificate Trust Settings**. Never share `rootCA-key.pem` or `certs/blindkick-key.pem`. [mkcert's iOS instructions](https://github.com/FiloSottile/mkcert#mobile-devices) and [Apple's certificate trust steps](https://developer.apple.com/library/archive/qa/qa1948/_index.html) describe this device setup.

4. In iPhone Safari, open `https://<BLINDKICK_MAC_IP>:8443`, replacing the placeholder with the IP printed above. Check `/api/health` first; the model should be ready for ball or Aim assist. Open **Live assistant**, select **Rear camera preferred**, and tap **Start camera and audio**. Allow camera access. The status shows the camera direction when Safari reports it. Changing the camera choice stops the old stream and starts a new one.

The page uses WSS for live frames on HTTPS. Camera frames go to the Mac for in-memory detection; sound plays on the iPhone through its selected audio output. Test the camera, frame boxes, stop behavior, and stereo cues with a coach or guide before using this for training. The user confirmed that the iPhone connection works and ball candidates appear; the updated preview and overlay still need a physical-device retest.

### Try the measured football profile

The normal launcher keeps YOLO11 Nano as the default. For the patterned red, yellow, and white football in the four local test videos, YOLO11 Small at 960 inference input and a 960-pixel portrait capture limit gave more continuous detections. Stop the HTTPS server with Ctrl+C, then run this from the repository root:

```zsh
python scripts/run_https.py --cert certs/blindkick.pem --key certs/blindkick-key.pem --lan --football-profile
```

The profile uses the locally downloaded `yolo11s.pt` in the repository root and explicitly selects the YOLO backend, even if a different detector or model was set in the shell. If the weights are missing, activate the virtual environment from the repository root and run `python -c "from ultralytics import YOLO; YOLO('yolo11s.pt')"` once. The weights come from [Ultralytics' official YOLO11 release](https://docs.ultralytics.com/models/yolo11/). The profile requests up to 960 × 960 from the browser; Safari may choose a smaller camera mode, which the debug panel reports. JPEG quality stays at 0.82. The backend now accepts portrait frames up to 1280 pixels high; raw frames are still processed in memory only. Reopen the iPhone page after restarting and check that Developer debug says `Model yolo11s.pt` and `YOLO input requested 960 px`. The profile is experimental until live iPhone FPS, false positives, and audio direction have been checked.

For a **lower-bandwidth iPhone trial** with the same model input, add `--capture-limit 720` to that command. On the four saved videos at about 8 FPS, the 720-pixel limit reduced median JPEG size from 89.2 KB to 47.8 KB, while fresh-track share changed from 88.6% to 87.3% and offline target losses from 2.8 to 4.2 per minute. This is a tradeoff on one patterned ball, not a guarantee of better live guidance. Compare actual iPhone round trip, server-receive gap, candidate share, and audio continuity in separate 60-second runs before choosing a limit.

### Check the corrected mobile preview

The preview preserves the camera's aspect ratio. Boxes use the decoded JPEG's pixel coordinates, with the same contain scaling and offsets as the displayed video. The green ball box uses the fresh detector box; a dashed last-seen box uses the tracker position. Directional audio still comes from the backend's image-space direction, not CSS positions. The app does not mirror either camera view.

After updating the code, stop the HTTPS server with Ctrl+C and run the same `run_https.py` command again. On the iPhone, reload the page; if Safari keeps old CSS or JavaScript, close that tab and reopen `https://<BLINDKICK_MAC_IP>:8443`. In **Live assistant**, show the ball at left, center, and right in portrait and landscape. Confirm that its shape looks natural, the box surrounds the ball, and the displayed direction and headphone cue agree with the unmirrored preview. Try **Front camera preferred** and **Restart camera**. **Stop assistance** must turn off the stream and guidance.

For diagnosis, enable **Show live developer debug panel** in Settings, then open the panel under the preview and select **Show exact processed JPEG with detection layers**. Blue boxes show raw model candidates, amber shows the smoothed track, lime shows the selected fresh detection, and a dashed box means last seen. The panel separates capture time, response gap, round-trip time, server decode, inference, and local storage time. It also shows candidate rejection reasons, thresholds, track ID, misses, frame age, and audio state. The configured YOLO input size is shown as a request because the library does not expose its actual internal padded tensor size through this response. **Download metadata log** explicitly exports up to 500 recent frame records; it contains no JPEGs or raw camera frames. If the box is aligned on the processed image but trails the moving live preview, compare its frame age and response gap before changing the model.

## Optional Roboflow soccerball detector

The [linked Universe model](https://universe.roboflow.com/ai-soccer-ball-tracking/ball_detection-e6g8x-rd4cj) is `ball_detection-e6g8x-rd4cj/2`, with `soccerball` and `dog` classes. This integration accepts only `soccerball` detections. Its published validation scores are for its own dataset, not this laptop webcam. It may miss a multicolored volleyball. Keep the default YOLO detector when you want to test both ball types; compare on the same physical football before deciding which works better.

Roboflow's [native Python Inference API](https://docs.roboflow.com/reference/inference/inference-python/native-python-api) runs this model in the local server process. A [private API key](https://docs.roboflow.com/reference/authentication/authentication/find-your-roboflow-api-key) and internet access are needed to download its metadata and weights initially. Camera frames remain on the local server during `model.infer`; the app does not call Roboflow's hosted prediction API. This optional backend adds a separate dependency, so the simulator and default YOLO setup work without a Roboflow account.

1. Sign up or sign in at [Roboflow](https://app.roboflow.com/). Open [Settings → API Keys](https://app.roboflow.com/settings/api) and copy or generate a **private API key**. Keep it on your Mac; do not paste it in chat or commit it to Git.
2. With the existing virtual environment active, install the optional package:

   ```bash
   python -m pip install -r requirements-roboflow.txt
   ```

3. In the same zsh terminal, enter the key without putting it into shell history, then start a separate local server port to avoid a stale port-8000 process:

   ```zsh
   printf 'Roboflow API key: '
   read -s ROBOFLOW_API_KEY
   printf '\n'
   export ROBOFLOW_API_KEY
   export BLINDKICK_DETECTOR=roboflow
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
   ```

4. Open `http://127.0.0.1:8001`, then check `http://127.0.0.1:8001/api/health`. It should show `"detector":"roboflow"` and `"model":"ready"`. In **Live assistant**, show a real football under even light and move it left, center, and right. Check the box and direction. The first model load can take longer while weights download. `"model":"unavailable"` means the key, package, model access, or network needs attention; the `model_error` field gives a brief hint.

To return to YOLO in that terminal, stop the server with Ctrl+C, run `unset BLINDKICK_DETECTOR ROBOFLOW_API_KEY`, and restart on your chosen port. The private key remains only in the terminal environment. Review [Roboflow's model licensing](https://roboflow.com/licensing) before distributing a product based on this backend.

## Use the simulator

1. Select the operating system's stereo headphone output. For AirPods, pair them in Bluetooth settings and choose them as output. Verify the operating system uses stereo playback.
2. Open **Settings**, press **Start audio**, and test left, center, and right at a comfortable volume. The browser requires this user gesture before audio can play.
3. Open **Simulation**, press **Start assistance**, and move the ball or goal sliders. Toggle visibility or tracking loss to confirm directional cues stop. Use **Stop assistance** at any time.
4. Test volume, mute, pulse interval, optional speech, and speech-only guidance. Sound plays on the device running the browser.

Simulation values are synthetic. A centered goal means only that its simulated image position is centered. It does not confirm body orientation, a clear path, or shot success.

## Try live football detection

1. Select stereo headphones in the operating system. In **Settings**, use the left, center, and right test buttons at a comfortable volume. Use the laptop browser at `http://127.0.0.1:8000`. Open **Live assistant** and check that the model reports ready.
2. Press **Start camera and audio**, allow browser camera permission, and show a football to the webcam in steady, even lighting. A green box, confidence, direction, processing time, round-trip time, and frame rates should appear after acquisition. Fresh detections produce stereo cues. A stable camera-centered detection produces a confirmation cue; it does not confirm body alignment.
3. Hold the ball still for 20 seconds. Move it to the left edge, center, and right edge; the box and direction should match the unmirrored preview. A short missed detection shows a dashed **LAST SEEN** box with no fresh direction.
4. Remove the ball for over 500 ms. Directional audio must stop, the current direction must clear, the state must become **TARGET LOST**, and the loss count must increase once. Put the ball back and check reacquisition.
5. In **Settings**, enable the developer debug panel. Check capture, sent, and processed FPS, dropped/throttled counts, candidate confidence, and detection age. Press **Stop assistance** and verify the camera indicator turns off.

## Try goal and aim assistance

1. In **Live assistant**, open its printable left and right goalpost marker links. Checked-in default copies are [left marker 0](../app/static/markers/goal_left_0.svg) and [right marker 1](../app/static/markers/goal_right_1.svg). Print each on A4 at **100% scale** without cropping or enlarging. Each black marker is 120 mm square. Keep its surrounding white margin clear.
2. With a coach, attach ID 0 to the **left** goalpost and ID 1 to the **right** goalpost as seen from the camera, with both sheets flat, facing the camera, at a similar height. The goal midpoint is computed from the marker centers in the camera image. It is not a measurement of body orientation, a clear path, distance, or shot success.
3. Select **Find goal**, then **Start camera and audio**. Both marker boxes and a goal-center box must appear before the app gives goal direction. Cover either marker: direction and directional audio must stop immediately. Reversed IDs also withhold direction.
4. Stop assistance, select **Aim assist**, and start again. Show the ball and both markers in the same camera view. Aim assist draws a separate ball box and shows its tracked confidence under **Ball in Aim assist**. It alternates the existing soft ball cue with three higher-pitched descending goal beeps; each cue pans toward its own target and never overlaps the other. Hold the goal midpoint in the central zone for at least 300 ms to hear one distinct confirmation chime. Cover a marker: goal audio stops while fresh ball audio continues. Hide the ball: ball audio stops while both visible markers continue goal audio. Remove both targets or press **Stop assistance**: directional audio stops.

In **Settings**, use **Test Ball Sound** and **Test Goal Sound** at a comfortable volume to learn the two cues. The test sounds play centrally on the selected output; use the existing left/center/right calibration buttons to check AirPods routing.

You can test marker recognition by placing the two printed sheets on a wall when a goal is unavailable. This checks only the camera and audio path. The default dictionary is OpenCV `DICT_4X4_50`. To change IDs, set `BLINDKICK_GOAL_LEFT_ID` and `BLINDKICK_GOAL_RIGHT_ID` to different values from 0 to 49 before starting the server; the app's marker links then use those IDs. Run `python scripts/generate_markers.py` to save printable SVG copies to `app/static/markers/`. Find goal works when the ball model is unavailable; Aim assist needs both the ball model and the markers.

## Supervised use

The Coach tab and manual training-stage controls are deferred. The current interface focuses on Simulation, Live assistant, Analytics, and Settings. Train only with a human guide or coach; camera detections cannot authorize movement or a shot or determine a shot outcome. The internal training-state module remains for future work but is not connected to the interface.

## Local session analytics

Each **Start camera and audio** run creates a local SQLite session after the camera opens. Processed frames save only metadata: time, mode, tracking state, confidence, target presence, loss events, and processing time. **Stop assistance** finishes the session. Open **Analytics** and select a session to see measured values; use **Refresh sessions** after a run. Sessions remain after a server restart. Simulation does not create live sessions.

The database defaults to `data/sessions.sqlite3` and is excluded from Git. Set `BLINDKICK_DB_PATH` before starting the server to use a different local file. `/api/sessions` lists recent sessions; `POST /api/sessions`, `POST /api/sessions/{id}/events` with `{"type":"attempt","outcome":"success"}` or `"miss"`, and `POST /api/sessions/{id}/finish` provide the local session API. Manual shot events are API-only while the Coach UI is deferred. No camera image, JPEG, or simulated detection is stored.

**Tracked frame share** is the fraction of processed frames with a fresh primary target (ball in Find ball, goal midpoint in Find goal/Aim assist). **Aim ball frame share** is separate. Acquisition and alignment times are measured for the first target in each mode period. Processing latency is server vision processing time; network round-trip and SQLite storage are not included. Empty measurements are shown as **Unavailable**. These measurements do not establish safe field performance.

The browser sends at most one JPEG frame per response over the local WebSocket. Default capture limits are 640 pixels wide and 720 pixels high, preserving the camera aspect ratio. The backend caps input at 1.5 MB and 1280×1280, limits processing to 8 FPS, and runs detection outside the async event loop. Server responses tell the browser when the next frame is permitted; normal throttling is counted separately from errors and losses. It does not save raw frames. Live audio uses only fresh detections, and stops on a missed or stale target, connection loss, or Stop assistance. Manual headphone, physical-ball, and printed-goal-marker verification remain pending.

Tracking acquires on one observation at confidence 0.40. A previously acquired ball can remain associated at confidence 0.25. A missing frame retains only a visibly dashed last-known box, with no directional audio. After 500 ms without a fresh detection, the backend emits a target-loss event. A nearby 0.25–0.40 candidate after expiry needs two fresh confirmations before it can establish a new track; a candidate at or above 0.40 can establish it immediately. This preserves the 500 ms audio freshness limit. Center alignment requires 300 ms of fresh, centered observations. **Best ball candidate** shows the strongest model confidence above the 0.15 model floor even when no track is active; the diagnostic panel identifies low confidence, association mismatch, and no candidate above that floor separately.

If the old track expires on a frame containing a fresh ball detection, that detection starts a new track immediately. This prevents a valid intermittent detection from being discarded during reacquisition.

For local tuning, set `BLINDKICK_FPS`, `BLINDKICK_ACQUIRE_CONFIDENCE`, `BLINDKICK_RETAIN_CONFIDENCE`, `BLINDKICK_ACQUISITION_FRAMES`, `BLINDKICK_LOSS_MS`, `BLINDKICK_ALIGNMENT_MS`, `BLINDKICK_CAPTURE_WIDTH` (up to 1280), `BLINDKICK_CAPTURE_HEIGHT` (up to 1280), `BLINDKICK_MODEL_SIZE` (640 or 960), or `BLINDKICK_JPEG_QUALITY` (0.3–0.95) before starting Uvicorn. Example: `BLINDKICK_CAPTURE_WIDTH=960 BLINDKICK_CAPTURE_HEIGHT=960 BLINDKICK_MODEL_SIZE=960 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

For a local YOLO26n comparison without changing code, stop the server and run `BLINDKICK_DETECTOR=yolo BLINDKICK_MODEL_PATH=yolo26n.pt BLINDKICK_CAPTURE_WIDTH=960 BLINDKICK_MODEL_SIZE=960 python -m uvicorn app.main:app --host 127.0.0.1 --port 8001`. The official weights download on first use; the model still needs evaluation on your football.
