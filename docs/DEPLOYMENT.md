# Găzduire și confidențialitate

Stadiul previzualizării Vercel și limitele procesării datelor. [Înapoi la prezentarea proiectului](../README.md).

## Vercel preview deployment

A Vercel deployment was explored as a **technical preview** of live detection but has not been verified. Deployment settings are maintained separately from this public repository. Hosting live inference requires checking function size, WebSocket behavior, model availability, persistent session storage and device performance. No model weights or API key are committed.

Before sharing the preview link, enable Vercel Deployment Protection for the project and invite only your team. The app has no user accounts or per-user authorization. Keep any Roboflow key out of Git; this preview uses the default YOLO backend. On the deployment, check `/api/health` for `"live_vision": true`, then test the HTTPS page, WSS camera connection, fresh ball and marker detections, audio direction, and Stop assistance on an iPhone with a coach or guide. A successful build alone does not establish live detection performance.

Vercel functions have temporary local storage. This preview puts SQLite under `/tmp`, so sessions and analytics can disappear on a restart and are not shared reliably across function instances. Do not rely on cloud analytics or the UI's local-session wording for durable records. A persistent database and a live iPhone acceptance test are required before treating the hosted version as a full release. WebSocket connections also end at the function duration limit; start assistance again if the connection ends. The 500 ms freshness watchdog still silences stale guidance.

## Privacy and limitations

Simulation captures no images. In the local setup, live vision sends JPEG frames to the same-origin Mac server for in-memory processing; frames are not stored or uploaded to an external AI service. Roboflow mode downloads model files when needed, but performs frame inference locally. A Vercel deployment would instead send frames to the hosted server, so its privacy copy must say that clearly before sharing it. The LAN HTTPS option has no user authentication, so use it only on a trusted private network and never expose it to the public internet. No obstacle detection or metric distance estimate is provided.

Ultralytics YOLO and its model weights have licensing terms that must be checked before commercial distribution. FastAPI and Uvicorn license information is available from their package metadata. The YOLO weights are downloaded locally at first launch and are not committed.

See [architecture](ARCHITECTURE_RO.md), [running](RUNNING.md), and [testing](TESTING.md) for the current technical status.
