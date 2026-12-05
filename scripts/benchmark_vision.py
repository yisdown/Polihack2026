"""Benchmark local football videos in memory; no camera images are written."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass
from math import ceil
from pathlib import Path
from statistics import mean, median
from time import perf_counter
import sys

import cv2
import torch
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Config
from app.guidance.direction import direction_for_pan
from app.vision.ball_detector import BallCandidate, _iou
from app.vision.frames import Frame
from app.vision.processor import VisionProcessor


@dataclass(frozen=True)
class Sample:
    source: str
    index: int
    at_ms: float
    image: object


def orient_frame(image, rotation):
    rotation = int(rotation) % 360
    if rotation == 90:
        return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    if rotation == 180:
        return cv2.rotate(image, cv2.ROTATE_180)
    if rotation == 270:
        return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return image


def load_frames(sources, limit, interval_s):
    yielded = 0
    for source in sources:
        path = Path(source)
        if path.is_dir():
            files = [p for p in sorted(path.iterdir()) if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
            for index, file in enumerate(files[:limit]):
                image = cv2.imread(str(file))
                if image is not None:
                    yielded += 1
                    yield Sample(path.name, index, index * interval_s * 1000, image)
            continue
        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            raise ValueError(f"Cannot open video: {path}")
        try:
            capture.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
            rotation = int(capture.get(cv2.CAP_PROP_ORIENTATION_META)) % 360
            fps = capture.get(cv2.CAP_PROP_FPS) or 30
            stride = max(1, round(fps * interval_s))
            index = count = 0
            while count < limit:
                ok, image = capture.read()
                if not ok:
                    break
                if index % stride == 0:
                    image = orient_frame(image, rotation)
                    yielded += 1
                    yield Sample(path.name, index, index / fps * 1000, image)
                    count += 1
                index += 1
        finally:
            capture.release()
    if not yielded:
        raise ValueError("No readable frames found")


def prepare(image, width, height, quality):
    scale = min(1, width / image.shape[1], height / image.shape[0])
    size = (max(1, round(image.shape[1] * scale)), max(1, round(image.shape[0] * scale)))
    resized = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    ok, jpeg = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, round(quality * 100)])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return cv2.imdecode(jpeg, cv2.IMREAD_COLOR), len(jpeg)


def percentile(values, fraction):
    values = sorted(values)
    return values[max(0, ceil(len(values) * fraction) - 1)] if values else None


def load_labels(path):
    if path is None:
        return None
    labels = {}
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            key = row["source"], int(row["frame_index"])
            if key in labels:
                raise ValueError(f"Duplicate label: {key}")
            if row["x1"].strip():
                box = tuple(float(row[name]) for name in ("x1", "y1", "x2", "y2"))
                if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
                    raise ValueError(f"Invalid normalized box: {key}")
                labels[key] = box
            else:
                if any(row[name].strip() for name in ("y1", "x2", "y2")):
                    raise ValueError(f"Incomplete empty-frame label: {key}")
                labels[key] = None
    return labels


def evaluate(samples, model_path, args, labels=None):
    model = YOLO(model_path)
    ball_class = next((int(key) for key, name in model.names.items()
                       if str(name).casefold() == args.ball_class.casefold()), None)
    if ball_class is None:
        raise ValueError(f"Model {model_path} has no class named {args.ball_class!r}")
    config = Config(confidence_threshold=args.acquire, retention_confidence_threshold=args.retain,
                    target_acquisition_frames=args.acquisition_frames, stale_timeout_ms=args.loss_ms)
    processors = {}
    clock_ms = [0.0]
    class PrecomputedDetector:
        candidates_now = []
        def candidates(self, _image):
            return self.candidates_now
    detector = PrecomputedDetector()
    rejection_reasons = Counter()
    frame_log = []
    times, confidences, jpeg_sizes = [], [], []
    detected = tracked = losses = 0
    tp = fp = fn = positive = negative = direction_correct = direction_total = valid_tracks = negative_fp_frames = 0
    ious, interruptions = [], []
    interruption_start, last_time = {}, {}
    frame_count = 0
    for sample in samples:
        frame_count += 1
        image, jpeg_bytes = prepare(sample.image, args.capture_width, args.capture_height, args.jpeg_quality)
        jpeg_sizes.append(jpeg_bytes)
        started = perf_counter()
        result = model.predict(image, classes=[ball_class], conf=config.model_candidate_floor, imgsz=args.model_size,
                               device=args.device, verbose=False)[0]
        times.append((perf_counter() - started) * 1000)
        candidates = [BallCandidate(tuple(int(round(float(v))) for v in box.xyxy[0]), float(box.conf[0]))
                      for box in result.boxes]
        strongest = max((candidate.confidence for candidate in candidates), default=0.0)
        confidences.append(strongest)
        detected += strongest >= args.acquire
        clock_ms[0] = sample.at_ms
        processor = processors.setdefault(sample.source,
            VisionProcessor(detector, config, clock=lambda: clock_ms[0] / 1000))
        detector.candidates_now = candidates
        state = processor.process(Frame(sample.index, "ball", image, image.shape[1], image.shape[0]))
        if state["candidate_rejection_reason"]:
            rejection_reasons[state["candidate_rejection_reason"]] += 1
        if args.frame_log:
            frame_log.append({"model": model_path, "source": sample.source, "frame_index": sample.index,
                "at_ms": round(sample.at_ms, 1), "candidates": state["raw_candidates"],
                "max_candidate_confidence": state["max_candidate_confidence"],
                "inference_ms": round(times[-1], 1), "status": state["status"],
                "accepted": state["target"] is not None, "rejection_reason": state["candidate_rejection_reason"],
                "track_id": state["track_id"], "detection_age_ms": state["detection_age_ms"]})
        tracked += state["target"] is not None
        losses += state["target_lost_event"]
        last_time[sample.source] = sample.at_ms
        if labels is None:
            continue
        key = sample.source, sample.index
        if key not in labels:
            raise ValueError(f"Missing label for sampled frame {key}")
        label = labels[key]
        predictions = [candidate for candidate in candidates if candidate.confidence >= args.acquire]
        if label is None:
            negative += 1
            fp += len(predictions)
            negative_fp_frames += bool(predictions)
            continue
        positive += 1
        truth = (label[0] * image.shape[1], label[1] * image.shape[0],
                 label[2] * image.shape[1], label[3] * image.shape[0])
        best_iou = max((_iou(candidate.bbox, truth) for candidate in predictions), default=0.0)
        if best_iou >= .5:
            tp += 1
            fp += len(predictions) - 1
            ious.append(best_iou)
        else:
            fn += 1
            fp += len(predictions)
        target = state["target"]
        target_box = target.get("raw_bbox", target["bbox"]) if target else None
        valid_target = target_box is not None and _iou(target_box, truth) >= .5
        valid_tracks += valid_target
        if not valid_target:
            interruption_start.setdefault(sample.source, sample.at_ms)
        else:
            if sample.source in interruption_start:
                interruptions.append(sample.at_ms - interruption_start.pop(sample.source))
            x = (truth[0] + truth[2]) / (2 * image.shape[1])
            direction_correct += target["direction"] == direction_for_pan(2 * x - 1)
            direction_total += 1
    minutes = sum((last + args.sample_every_seconds * 1000) / 60000 for last in last_time.values())
    report = {"model": model_path, "frames": frame_count, "capture_limit": [args.capture_width, args.capture_height],
              "model_size": args.model_size, "jpeg_quality": args.jpeg_quality,
              "candidate_at_acquire_share": round(detected / frame_count, 4),
              "fresh_track_share": round(tracked / frame_count, 4) if args.sample_every_seconds * 1000 <= args.loss_ms / 2 else None,
              "target_losses_per_minute": round(losses / minutes, 2) if minutes and args.sample_every_seconds * 1000 <= args.loss_ms / 2 else None,
              "median_confidence": round(median(confidences), 4),
              "median_inference_ms": round(median(times), 1), "p95_inference_ms": round(percentile(times, .95), 1),
              "median_jpeg_bytes": round(median(jpeg_sizes))}
    report["candidate_rejection_reasons"] = dict(rejection_reasons)
    if labels is not None:
        report.update({"positive_frames": positive, "negative_frames": negative,
                       "recall_iou50": round(tp / positive, 4) if positive else None,
                       "precision_iou50": round(tp / (tp + fp), 4) if tp + fp else None,
                       "false_positive_boxes": fp,
                       "negative_frame_false_positive_rate": round(negative_fp_frames / negative, 4) if negative else None,
                       "valid_tracking_share": round(valid_tracks / positive, 4) if positive else None,
                       "mean_matched_iou": round(mean(ious), 4) if ious else None,
                       "direction_accuracy_on_tracked_frames": round(direction_correct / direction_total, 4)
                           if direction_total else None,
                       "mean_completed_interruption_ms": round(mean(interruptions), 1) if interruptions else None,
                       "mean_reacquisition_ms": round(mean(interruptions), 1) if interruptions else None})
    if args.frame_log:
        with args.frame_log.open("a", encoding="utf-8") as file:
            for entry in frame_log:
                file.write(json.dumps(entry) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", help="Local videos or image directories")
    parser.add_argument("--frames", type=int, default=20, help="Maximum sampled frames per source")
    parser.add_argument("--sample-every-seconds", type=float, default=1.0)
    parser.add_argument("--device", choices=["cpu", "mps"], default="cpu")
    parser.add_argument("--model", action="append", help="Repeat to compare models; defaults to yolo11n.pt")
    parser.add_argument("--ball-class", default="sports ball")
    parser.add_argument("--capture-width", type=int, default=640)
    parser.add_argument("--capture-height", type=int, default=720)
    parser.add_argument("--jpeg-quality", type=float, default=.82)
    parser.add_argument("--model-size", type=int, choices=[640, 960], default=640)
    parser.add_argument("--acquire", type=float, default=.40)
    parser.add_argument("--retain", type=float, default=.25)
    parser.add_argument("--acquisition-frames", type=int, default=1)
    parser.add_argument("--loss-ms", type=int, default=500)
    parser.add_argument("--labels", type=Path, help="CSV: source,frame_index,x1,y1,x2,y2; normalized box or blank for no ball")
    parser.add_argument("--frame-log", type=Path, help="Write metadata-only JSONL for each sampled frame")
    args = parser.parse_args()
    if (args.frames < 1 or args.sample_every_seconds <= 0 or
            not 160 <= args.capture_width <= 1280 or not 160 <= args.capture_height <= 1280 or
            not .3 <= args.jpeg_quality <= .95):
        parser.error("Invalid frame count, sample interval, capture size, or JPEG quality")
    if args.device == "mps" and not torch.backends.mps.is_available():
        parser.error("MPS is unavailable on this installation")
    labels = load_labels(args.labels)
    if args.frame_log:
        args.frame_log.write_text("", encoding="utf-8")
    for model_path in args.model or ["yolo11n.pt"]:
        print(evaluate(load_frames(args.sources, args.frames, args.sample_every_seconds), model_path, args, labels))
    if labels is None:
        print("Candidate and tracking shares are not recall or precision. Supply verified labels for those metrics.")
    if args.sample_every_seconds * 1000 > args.loss_ms / 2:
        print("Tracking/loss rates omitted: sample interval is too sparse for the configured loss timeout.")


if __name__ == "__main__":
    main()
