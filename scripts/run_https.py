"""Start BlindKick with a trusted development certificate on localhost or LAN."""

import argparse
import os
from pathlib import Path
import sys

import uvicorn


def build_options(cert: Path, key: Path, port: int = 8443, lan: bool = False) -> dict:
    cert = cert.expanduser().resolve()
    key = key.expanduser().resolve()
    if not cert.is_file() or not key.is_file():
        raise ValueError("Certificate and key files must exist; generate them with mkcert first")
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    return {"app": "app.main:app", "host": "0.0.0.0" if lan else "127.0.0.1",
            "port": port, "ssl_certfile": str(cert), "ssl_keyfile": str(key)}


def football_profile_settings(model: Path, capture_limit: int = 960) -> dict[str, str]:
    if not model.is_file():
        raise ValueError(f"Football profile needs {model}; download YOLO11 Small weights first")
    if capture_limit not in {720, 960}:
        raise ValueError("Football capture limit must be 720 or 960 pixels")
    return {"BLINDKICK_DETECTOR": "yolo", "BLINDKICK_MODEL_PATH": str(model), "BLINDKICK_MODEL_SIZE": "960",
            "BLINDKICK_CAPTURE_WIDTH": str(capture_limit), "BLINDKICK_CAPTURE_HEIGHT": str(capture_limit)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cert", type=Path, required=True, help="mkcert server certificate")
    parser.add_argument("--key", type=Path, required=True, help="matching private key; never share it")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--lan", action="store_true", help="bind to LAN interfaces for a trusted private network")
    parser.add_argument("--football-profile", action="store_true",
                        help="use measured YOLO11 Small / 960-pixel football settings")
    parser.add_argument("--capture-limit", type=int, choices=[720, 960], default=960,
                        help="football profile JPEG dimension limit; 720 permits a lower-bandwidth trial")
    args = parser.parse_args()
    if args.capture_limit != 960 and not args.football_profile:
        parser.error("--capture-limit requires --football-profile")
    try:
        options = build_options(args.cert, args.key, args.port, args.lan)
    except ValueError as error:
        parser.error(str(error))
    if args.lan:
        print("LAN mode: use only on a trusted private network; do not forward this port to the internet.", flush=True)
    if args.football_profile:
        model = Path(__file__).resolve().parents[1] / "yolo11s.pt"
        try:
            os.environ.update(football_profile_settings(model, args.capture_limit))
        except ValueError as error:
            parser.error(str(error))
        print(f"Football profile: YOLO11 Small, 960 input, {args.capture_limit}-pixel capture limit.", flush=True)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    uvicorn.run(**options)


if __name__ == "__main__":
    main()
