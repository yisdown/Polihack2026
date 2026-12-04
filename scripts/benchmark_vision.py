"""Local-only detector comparison on user-supplied frames; no image files are written."""

import argparse
from pathlib import Path
from statistics import median
from time import perf_counter

import cv2
import numpy as np
import torch
from ultralytics import YOLO


def load_frames(source: str, limit: int):
    if source == "synthetic":
        return [np.zeros((540, 960, 3), dtype=np.uint8)] * limit
    path = Path(source)
    frames = []
    if path.is_dir():
        for item in sorted(path.iterdir()):
            if item.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            frame = cv2.imread(str(item))
            if frame is not None:
                frames.append(frame)
            if len(frames) >= limit:
                break
    else:
        capture = cv2.VideoCapture(str(path))
        try:
            while len(frames) < limit:
                ok, frame = capture.read()
                if not ok:
                    break
                frames.append(frame)
        finally:
            capture.release()
    if not frames:
        raise ValueError("No readable frames found in source")
    return frames


def percentile(values, fraction):
    values = sorted(values)
    return values[int((len(values) - 1) * fraction)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Video path, image directory, or 'synthetic' for timing only")
    parser.add_argument("--frames", type=int, default=20)
    parser.add_argument("--device", choices=["cpu", "mps"], default="cpu")
    args = parser.parse_args()
    if args.device == "mps" and not torch.backends.mps.is_available():
        parser.error("MPS is unavailable on this installation")
    frames = load_frames(args.source, args.frames)
    model = YOLO("yolo11n.pt")
    ball_class = next(int(key) for key, name in model.names.items() if name == "sports ball")
    print(f"source={args.source} frames={len(frames)} device={args.device}; detection rates are not recall without ball-present labels")
    print("capture jpeg model | median_ms p95_ms | detected@.25 detected@.35 detected@.45 | median_conf")
    for capture_width in (640, 960):
        for quality in (.65, .82):
            for model_size in (640, 960):
                times, confidences = [], []
                for frame in frames:
                    scale = min(1, capture_width / frame.shape[1], 720 / frame.shape[0])
                    resized = cv2.resize(frame, (round(frame.shape[1] * scale), round(frame.shape[0] * scale)))
                    _, encoded = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, round(quality * 100)])
                    decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
                    started = perf_counter()
                    result = model.predict(decoded, classes=[ball_class], conf=.15, imgsz=model_size,
                                           device=args.device, verbose=False)[0]
                    times.append((perf_counter() - started) * 1000)
                    confidences.append(max((float(box.conf[0]) for box in result.boxes), default=0.0))
                rates = [sum(conf >= threshold for conf in confidences) / len(confidences)
                         for threshold in (.25, .35, .45)]
                print(f"{capture_width:>7} {quality:>4.2f} {model_size:>5} | {median(times):>9.1f} {percentile(times,.95):>6.1f} | "
                      f"{rates[0]:>12.0%} {rates[1]:>12.0%} {rates[2]:>12.0%} | {median(confidences):.2f}")


if __name__ == "__main__":
    main()
