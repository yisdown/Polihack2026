from scripts.analyze_diagnostics import summarize


def test_diagnostics_separate_model_miss_from_watchdog_and_measure_latency():
    entries = [
        {"at_ms": 0, "status": "tracking", "outcome": "fresh_target", "guidance_target_active": True,
         "raw_candidates": [{"confidence": .8}], "timing": {"capture_ms": 20, "inference_ms": 40}},
        {"at_ms": 125, "status": "searching", "outcome": "no_candidate_above_model_floor",
         "guidance_target_active": False, "raw_candidates": [],
         "rejection_reason": "no_candidate_above_model_floor", "timing": {"capture_ms": 30, "inference_ms": 50}},
        {"at_ms": 500, "status": "watchdog", "outcome": "no_fresh_detection",
         "guidance_target_active": False, "timing": {"capture_ms": 30}},
    ]
    report = summarize(entries)
    assert report["processed_frames"] == 2
    assert report["raw_candidate_frame_share"] == .5
    assert report["fresh_track_frame_share"] == .5
    assert report["capture_ms"] == {"median": 25.0, "p95": 30}
    assert report["watchdog_triggers"] == {"no_fresh_detection": 1}
    assert report["candidate_rejections"] == {"no_candidate_above_model_floor": 1}
