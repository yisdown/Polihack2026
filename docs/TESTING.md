# Teste, măsurători și diagnostic

Comenzi, rezultate și limitele dovezilor. [Înapoi la prezentarea proiectului](../README.md).

## Tests

```bash
python -m pytest -q
node --test tests/*.mjs
```

Automated tests mock the AI models, including Roboflow's output format and the live WebSocket path. A separate local WebSocket check with the real YOLO model and a synthetic blank JPEG verifies its inference path. Four real local football videos are now available for offline comparison, but their frames have not been independently labeled for recall, precision, IoU, or false-positive measurement. Manual device checks are still required for iPhone camera capture, stereo routing, perceived Bluetooth latency, connection loss, mute, speech-only mode, background tab pausing, and Stop Assistance before supervised demonstration.

The four local `IMG_1522.MOV`–`IMG_1525.MOV` clips were sampled at about 8 FPS, rotated upright using their video metadata, proportionally resized, JPEG encoded and decoded, then replayed through the real detector and tracker. No frames were saved. These clips show one patterned indoor football and do not test other ball types or backgrounds.

| Configuration | Frames | Candidate ≥0.40 | Fresh track share | Target losses/min | Median / P95 inference | Median JPEG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| YOLO11 Nano, 720 capture height, 640 input, JPEG 0.82 | 369 | 69.7% | 71.3% | 12.5 | 15.8 / 18.3 ms | 47.8 KB |
| YOLO11 Small, 960 capture height, 960 input, JPEG 0.82 | 369 | 87.3% | 88.6% | 2.8 | 50.5 / 52.9 ms | 89.2 KB |

These are **offline candidate and tracking rates, not recall**. The frame samples do not have verified ground-truth boxes or a useful no-ball set; precision, false-positive rate, IoU, and the proposed 95% recall target remain unmeasured. The tracker used each video's sample timestamps; the table does not establish iPhone network round-trip or processed FPS. On a separate 44-frame, one-frame-per-second sample, YOLO11 Small at 960 input found candidates ≥0.40 on 81.8% with 480×640 capture limits, 86.4% with 720 height, and 90.9% with 960 height at JPEG 0.82. JPEG 0.65 and 0.95 at 960 height gave 81.8% and 88.6%, respectively, so 0.82 was retained. YOLO11 Medium and YOLO26 Medium took about 114–115 ms median inference at 960 input on a 43-frame sample, leaving little time for an 8 FPS capture and network loop. YOLO26 Medium's candidate rate was higher on that small sample, but it was not chosen without an end-to-end latency and false-positive check.

To repeat the benchmark from `blindkick-ai` with your own consented videos, run one configuration per command:

```bash
python scripts/benchmark_vision.py ~/Downloads/IMG_1522.MOV ~/Downloads/IMG_1523.MOV ~/Downloads/IMG_1524.MOV ~/Downloads/IMG_1525.MOV --frames 500 --sample-every-seconds 0.125 --model yolo11n.pt --capture-width 640 --capture-height 720 --model-size 640
python scripts/benchmark_vision.py ~/Downloads/IMG_1522.MOV ~/Downloads/IMG_1523.MOV ~/Downloads/IMG_1524.MOV ~/Downloads/IMG_1525.MOV --frames 500 --sample-every-seconds 0.125 --model yolo11s.pt --capture-width 640 --capture-height 960 --model-size 960
```

The script also accepts `--jpeg-quality`, `--acquire`, `--retain`, `--acquisition-frames`, `--loss-ms`, `--ball-class`, and repeated `--model` options. For measured recall, precision, box IoU, and direction accuracy, pass `--labels` with a CSV containing `source,frame_index,x1,y1,x2,y2`; box values are normalized to 0–1, and an empty box means a verified no-ball frame. Every sampled frame needs a label. A separate no-ball video is needed to estimate false positives usefully. No images are saved by the benchmark.

### Diagnose persistent iPhone interruptions

The paired standalone YOLO and `VisionProcessor` replay on the four local videos at the Small / 960 profile produced 369 sampled frames: 36 had **no model candidate above 0.15**, 2 were rejected below the retention threshold, and 4 had an association mismatch. Fresh target tracking was present on 327/369 frames (88.6%). The candidate rate is not verified recall because these videos have no independent frame labels. Per-frame model boxes, confidence, inference time, accepted status, and exact rejection reason can be reproduced without saving camera images:

```bash
python scripts/benchmark_vision.py ~/Downloads/IMG_1522.MOV ~/Downloads/IMG_1523.MOV ~/Downloads/IMG_1524.MOV ~/Downloads/IMG_1525.MOV --frames 500 --sample-every-seconds 0.125 --model yolo11s.pt --capture-width 640 --capture-height 960 --model-size 960 --frame-log /tmp/blindkick-frames.jsonl
```

The WebSocket now places session metadata in a bounded queue and returns vision results before SQLite writes. It reports the latest completed write time, queue depth, and write-error count; a full queue explicitly reports skipped analytics frames. Session finish flushes pending metadata. In a warmed in-process replay of 30 frames from `IMG_1522.MOV`, the previous commit (inline SQLite writes) measured **7.75 FPS** both with and without analytics; median round trip was **38.3 ms without / 39.4 ms with analytics**. The updated commit measured **7.77 / 7.78 FPS** and **34.3 / 34.6 ms** respectively; P95 round trip was **41.2 / 41.9 ms** and the median asynchronous SQLite write was **1.3 ms**. All 30 enabled frames were recorded in both runs. The difference between separate runs is small and may reflect normal CPU variability; the structural fix is that responses no longer await the SQLite write. This test excludes Safari capture, Wi-Fi, display, and audio. Repeat the backend replay with:

```bash
python scripts/benchmark_backend.py ~/Downloads/IMG_1522.MOV --frames 30 --model yolo11s.pt
```

New sessions also record the server's actual frame-receive time, raw candidate count and best confidence, and the tracker rejection reason. `/api/sessions/{id}` reports median/P95 server-receive gaps, ball candidate share, no-candidate frames, and rejection counts. These fields are unavailable for older sessions; their existing SQLite event timestamps mark the asynchronous write, so they cannot establish when a frame arrived. No camera image is stored. If **Best ball candidate** is at least 40% but guidance is unavailable, inspect the Developer debug lines `Selected … rejected …` and `Watchdog …`; a candidate can be withheld because its box does not match the active track or because the response is already old. Keep the 500 ms freshness limit until the live timing log identifies the cause.

One iPhone debug report showed a different setup: `yolo26n.pt`, 640 inference input, 960 × 720 capture, 2.3 processed FPS, and 17 of 26 frames dropped after reaching about 1,000 ms of age. One displayed frame had 89 ms capture, 27 ms round trip, and 1 ms scheduler drift; the full per-frame capture series was not exported. The earlier async `canvas.toBlob` encoder has therefore been rolled back to the immediate `toDataURL` path while preserving canvas reuse and capture/encode timing. This is a targeted rollback, not proof that encoding caused every late frame. Retest after a full server restart with `--football-profile`; stale frames still never produce directional audio.

For the missing **60-second physical iPhone check**, restart the HTTPS server with `--football-profile`, reload Safari, and in **Settings** enable **Show live developer debug panel**. In **Live assistant**, select **Find ball** and open **Developer debug**. Hold the football still in good light for 60 seconds with a guide, then select **Download metadata log** before or after **Stop assistance**. The JSON file stays on the iPhone until you deliberately share it; it has timing, candidate boxes, and tracker state, but no JPEG or raw image. Transfer it to this Mac and run `python scripts/analyze_diagnostics.py /path/to/blindkick-vision-diagnostics.json`. The summary reports frame availability, approximate guidance time, interruptions, median/P95 capture, encode, inference, round trip and storage times, watchdog counts, and rejection reasons. The log also records capture, send, response, valid detection, next scheduled frame, watchdog deadline, and schedule drift timestamps in the browser's monotonic clock. A screen recording is useful for visual context but does not replace this log.

Next, with a guide, move the camera left/right, move the ball, partly obstruct and remove it, reintroduce it, restart the camera, and verify Stop assistance. Confirm left/center/right sound with AirPods. Guidance must stop when the target is missing or stale. The 95% stationary availability goal remains unverified until this physical test and independent ball/no-ball labels exist. Hybrid image tracking and a controlled training fallback remain evaluation options; neither is enabled without drift and false-tracking evidence.

A local 20-frame WebSocket run with blank JPEGs and server-directed pacing measured 17.4 ms median processing time, 18.6 ms steady median round-trip time, and 7.32 steady frames per second. An intentionally early frame returned `throttled`, not an error. The first inference may be slower because it warms the model. Real-ball detection stability must still be measured with the webcam.
