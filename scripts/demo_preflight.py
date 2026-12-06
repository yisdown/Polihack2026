"""Check the local BlindKick demo server before presenting on iPhone."""

import argparse
import json
from pathlib import Path
import ssl
import subprocess
import sys
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def ca_file():
    try:
        ca_root = subprocess.check_output(
            ["mkcert", "-CAROOT"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    path = Path(ca_root) / "rootCA.pem"
    return path if path.is_file() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="https://127.0.0.1:8443",
                        help="base URL of the already running local server")
    parser.add_argument("--lan-ip", help="Mac LAN IP that the iPhone will open")
    parser.add_argument("--expected-model", default="yolo11s.pt")
    args = parser.parse_args()
    parsed = urlparse(args.url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.path not in {"", "/"}:
        parser.error("--url must be a server base URL such as https://127.0.0.1:8443")

    failures = []

    def check(label, condition, remedy):
        print(f"{'PASS' if condition else 'FAIL'}  {label}")
        if not condition:
            failures.append(remedy)

    model = ROOT / args.expected_model
    check(f"model file: {args.expected_model}", model.is_file() and model.stat().st_size > 0,
          f"Download {args.expected_model} as described in docs/RUNNING.md.")
    for side, marker_id in (("left", 0), ("right", 1)):
        path = ROOT / "app" / "static" / "markers" / f"goal_{side}_{marker_id}.svg"
        check(f"printable {side} marker", path.is_file(), "Restore the checked-in marker SVG files.")

    cert = ROOT / "certs" / "blindkick.pem"
    key = ROOT / "certs" / "blindkick-key.pem"
    if parsed.scheme == "https":
        check("local HTTPS certificate and key", cert.is_file() and key.is_file(),
              "Generate certs/blindkick.pem and certs/blindkick-key.pem with mkcert (docs/RUNNING.md).")
        if args.lan_ip and cert.is_file():
            try:
                names = ssl._ssl._test_decode_cert(str(cert))["subjectAltName"]
                included = ("IP Address", args.lan_ip) in names
            except (OSError, KeyError, ssl.SSLError):
                included = False
            check(f"certificate covers iPhone address {args.lan_ip}", included,
                  f"Regenerate the mkcert certificate with {args.lan_ip} and restart the server.")
        root_ca = ca_file()
        check("mkcert root CA available for HTTPS verification", root_ca is not None,
              "Run mkcert -install on this Mac and follow docs/RUNNING.md.")
        context = ssl.create_default_context(cafile=str(root_ca)) if root_ca else ssl.create_default_context()
    else:
        context = None
        check("HTTP is loopback-only", parsed.hostname in {"127.0.0.1", "localhost"},
              "Use HTTPS for LAN or iPhone access.")

    def get(path):
        with urlopen(args.url.rstrip("/") + path, timeout=5, context=context) as response:
            return response.read()

    try:
        health = json.loads(get("/api/health"))
        config = json.loads(get("/api/config"))
        check("live vision ready", health.get("live_vision") is True,
              f"Check server logs and /api/health: {health.get('model_error') or 'model unavailable'}")
        check(f"server model: {args.expected_model}", health.get("model_name") == args.expected_model,
              "Restart scripts/run_https.py with --football-profile.")
        capture = (config.get("capture_width"), config.get("capture_height"))
        check(f"YOLO input 960 px; capture limit {capture[0]} x {capture[1]}",
              config.get("model_input_size") == 960 and capture in {(960, 960), (720, 720)},
              "Restart scripts/run_https.py with --football-profile; optionally use --capture-limit 720.")
        check("goal-marker detection ready", health.get("goal_vision") is True,
              "Check /api/health and server logs for OpenCV ArUco support.")
        page = get("/")
        check("interface and sound-test controls served",
              all(item in page for item in (b"Live assistant", b"test-ball-sound", b"test-goal-sound")),
              "Check that the updated app/static/index.html is served.")
        for side in ("left", "right"):
            svg = get(f"/api/goal-marker/{side}.svg")
            check(f"{side} marker route", b"<svg" in svg,
                  f"Check /api/goal-marker/{side}.svg on the running server.")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        check("local server reachable with verified TLS", False,
              f"Start/restart the HTTPS server and check its certificate: {error}")

    if failures:
        print("\nBefore the demo:")
        for remedy in dict.fromkeys(failures):
            print(f"- {remedy}")
        return 1
    print("\nAutomated preflight passed. Test camera, AirPods direction, markers and Stop manually.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
