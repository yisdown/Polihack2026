# Găzduire și confidențialitate

Stadiul previzualizării Vercel și limitele procesării datelor. [Înapoi la prezentarea proiectului](../README.md).

## Vercel preview deployment

This repository includes a Vercel FastAPI configuration for a **technical preview** of live detection. The deployment has not been verified on Vercel yet. Import `https://github.com/yisdown/Polihack2026` in Vercel and leave **Root Directory** at the repository root (`.`). The local `blindkick-ai` folder is itself that Git repository. Leave the framework detected as FastAPI and use the repository's build command. Enable Fluid Compute and confirm that the project is eligible for **Large Functions**: the installed YOLO/PyTorch dependencies exceed the standard Python function size limit. The build downloads the default `yolo11n.pt` weights; no model weights or API key are committed. The Vercel Python runtime defaults to Python 3.12, while the local instructions below use 3.11.

Before sharing the preview link, enable Vercel Deployment Protection for the project and invite only your team. The app has no user accounts or per-user authorization. Keep any Roboflow key out of Git; this preview uses the default YOLO backend. On the deployment, check `/api/health` for `"live_vision": true`, then test the HTTPS page, WSS camera connection, fresh ball and marker detections, audio direction, and Stop assistance on an iPhone with a coach or guide. A successful build alone does not establish live detection performance.

Vercel functions have temporary local storage. This preview puts SQLite under `/tmp`, so sessions and analytics can disappear on a restart and are not shared reliably across function instances. Do not rely on cloud analytics or the UI's local-session wording for durable records. A persistent database and a live iPhone acceptance test are required before treating the hosted version as a full release. WebSocket connections also end at the function duration limit; start assistance again if the connection ends. The 500 ms freshness watchdog still silences stale guidance.

## Privacy and limitations

Simulation captures no images. In the local setup, live vision sends JPEG frames to the same-origin Mac server for in-memory processing; frames are not stored or uploaded to an external AI service. Roboflow mode downloads model files when needed, but performs frame inference locally. A Vercel deployment would instead send frames to the hosted server, so its privacy copy must say that clearly before sharing it. The LAN HTTPS option has no user authentication, so use it only on a trusted private network and never expose it to the public internet. No obstacle detection or metric distance estimate is provided.

Ultralytics YOLO and its model weights have licensing terms that must be checked before commercial distribution. FastAPI and Uvicorn license information is available from their package metadata. The YOLO weights are downloaded locally at first launch and are not committed.

See [ROADMAP.md](../ROADMAP.md) for milestones and [AGENTS.md](../AGENTS.md) for project rules.
