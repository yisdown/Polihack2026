"""Start BlindKick with a trusted development certificate on localhost or LAN."""

import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cert", type=Path, required=True, help="mkcert server certificate")
    parser.add_argument("--key", type=Path, required=True, help="matching private key; never share it")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--lan", action="store_true", help="bind to LAN interfaces for a trusted private network")
    args = parser.parse_args()
    try:
        options = build_options(args.cert, args.key, args.port, args.lan)
    except ValueError as error:
        parser.error(str(error))
    if args.lan:
        print("LAN mode: use only on a trusted private network; do not forward this port to the internet.", flush=True)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    uvicorn.run(**options)


if __name__ == "__main__":
    main()
