"""Summarize an exported iPhone metadata log; no camera images are read."""

import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median


def percentile(values, fraction):
    values = sorted(values)
    return values[max(0, ceil(len(values) * fraction) - 1)] if values else None


def summarize(entries, freshness_ms=500):
    frames = [entry for entry in entries if entry.get("timing") and
              entry.get("status") not in {"watchdog", "stopped"} and
              entry.get("outcome") not in {"rate_limited"}]
    def timing(name):
        values = [entry["timing"][name] for entry in frames
                  if isinstance(entry["timing"].get(name), (int, float))]
        return {"median": round(median(values), 1), "p95": round(percentile(values, .95), 1)} if values else None
    fresh = [entry for entry in frames if entry.get("outcome") == "fresh_target"]
    reasons = Counter(entry["rejection_reason"] for entry in frames if entry.get("rejection_reason"))
    watchdogs = Counter(entry["outcome"] for entry in entries
                        if entry.get("status") == "watchdog")
    guidance_ms = 0
    interruptions = []
    if entries:
        began = entries[0]["at_ms"]
        ended = entries[-1]["at_ms"]
        gaps = []
        last_good_end = began
        for index, entry in enumerate(entries[:-1]):
            next_at = entries[index + 1]["at_ms"]
            if entry.get("guidance_target_active"):
                duration = max(0, min(next_at - entry["at_ms"], freshness_ms))
                guidance_ms += duration
                if entry["at_ms"] > last_good_end:
                    gaps.append(entry["at_ms"] - last_good_end)
                last_good_end = entry["at_ms"] + duration
        if ended > last_good_end:
            gaps.append(ended - last_good_end)
        interruptions = [gap for gap in gaps if gap > 0]
    else:
        began = ended = 0
    return {"logged_duration_ms": ended - began, "processed_frames": len(frames),
            "raw_candidate_frame_share": round(sum(bool(entry.get("raw_candidates")) for entry in frames) / len(frames), 4)
                if frames else None,
            "fresh_track_frame_share": round(len(fresh) / len(frames), 4) if frames else None,
            "estimated_guidance_time_share": round(guidance_ms / (ended - began), 4) if ended > began else None,
            "interruption_count": len(interruptions),
            "average_interruption_ms": round(sum(interruptions) / len(interruptions), 1) if interruptions else None,
            "maximum_interruption_ms": max(interruptions) if interruptions else None,
            "capture_ms": timing("capture_ms"), "draw_ms": timing("draw_ms"),
            "encode_ms": timing("encode_ms"), "inference_ms": timing("inference_ms"),
            "round_trip_ms": timing("round_trip_ms"), "storage_ms": timing("storage_ms"),
            "capture_gap_ms": timing("capture_gap_ms"), "response_gap_ms": timing("response_gap_ms"),
            "schedule_drift_ms": timing("schedule_drift_ms"),
            "watchdog_triggers": dict(watchdogs), "candidate_rejections": dict(reasons)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    path = args.log.expanduser()
    if not path.is_file():
        parser.error(f"Diagnostic log not found: {path}. Download it on the iPhone, transfer it to this Mac, then pass its actual path.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        parser.error(f"Could not read diagnostic JSON: {error}")
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        parser.error("Expected exported BlindKick diagnostics with an entries array")
    print(json.dumps(summarize(data["entries"]), indent=2))


if __name__ == "__main__":
    main()
