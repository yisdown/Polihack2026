from app.vision.ball_detector import BallCandidate
from app.config import Config
from app.vision.rate_limit import FrameRateLimiter
from app.vision.tracker import BallTracker
import pytest


def ball(x1=10, confidence=.9):
    return BallCandidate((x1, 10, x1 + 20, 30), confidence)


def test_monotonic_rate_limit_and_retry():
    limiter = FrameRateLimiter(8)
    assert limiter.admit(1000)
    assert not limiter.admit(1124)
    assert limiter.remaining_ms(1124) == 1
    assert limiter.admit(1125)
    assert limiter.remaining_ms(1125) == 125


def test_confidence_hysteresis_missed_frame_and_genuine_loss():
    tracker = BallTracker(Config(target_acquisition_frames=2))
    assert tracker.update([ball(confidence=.3)], 100, 0)["target"] is None
    assert tracker.update([ball()], 100, 125)["status"] == "searching"
    acquired = tracker.update([ball()], 100, 250)
    assert acquired["target"]["id"] == 1
    missing = tracker.update([], 100, 375)
    assert missing["status"] == "tracking"
    assert missing["target"] is None
    assert missing["track"]["fresh"] is False
    assert not missing["target_lost_event"]
    retained = tracker.update([ball(x1=14, confidence=.3)], 100, 500)
    assert retained["target"]["id"] == 1
    assert retained["target"]["bbox"] == [12, 10, 32, 30]
    assert retained["target"]["raw_bbox"] == [14, 10, 34, 30]
    assert tracker.update([], 100, 875)["status"] == "tracking"
    lost = tracker.update([], 100, 1001)
    assert lost["status"] == "target_lost"
    assert lost["target"] is None and lost["track"] is None
    assert lost["target_lost_event"]
    assert not tracker.update([], 100, 1126)["target_lost_event"]
    assert tracker.update([ball()], 100, 1251)["target"] is None
    assert tracker.update([ball()], 100, 1376)["target"]["id"] == 2


def test_alignment_requires_stable_time_and_fresh_detection():
    tracker = BallTracker(Config(target_acquisition_frames=2))
    centered = ball(x1=40)
    tracker.update([centered], 100, 0)
    assert tracker.update([centered], 100, 125)["status"] == "tracking"
    assert tracker.update([centered], 100, 350)["status"] == "tracking"
    assert tracker.update([centered], 100, 426)["status"] == "aligned"
    assert tracker.update([], 100, 500)["status"] == "tracking"
    assert tracker.update([centered], 100, 550)["status"] == "tracking"


def test_direction_and_target_identity_with_multiple_candidates():
    tracker = BallTracker(Config(target_acquisition_frames=2))
    left = ball(10, .7)
    right = ball(70, .95)
    tracker.update([left], 100, 0)
    result = tracker.update([left], 100, 125)
    assert result["target"]["direction"] == "left"
    result = tracker.update([left, right], 100, 250)
    assert result["target"]["id"] == 1
    assert result["target"]["direction"] == "left"
    assert tracker.update([], 100, 800)["target_lost_event"]
    tracker.update([right], 100, 925)
    result = tracker.update([right], 100, 1050)
    assert result["target"]["direction"] == "right"


def test_acquisition_survives_one_miss_and_lower_second_confidence():
    tracker = BallTracker(Config(target_acquisition_frames=2))
    assert tracker.update([ball(confidence=.52)], 100, 0)["target"] is None
    assert tracker.update([], 100, 125)["status"] == "searching"
    result = tracker.update([ball(x1=12, confidence=.31)], 100, 250)
    assert result["target"]["id"] == 1
    assert result["target"]["confidence"] == .31


def test_default_acquires_single_52_percent_detection_and_follows_movement():
    tracker = BallTracker()
    first = tracker.update([ball(x1=10, confidence=.52)], 100, 0)
    assert first["target"]["id"] == 1
    assert first["target"]["direction"] == "left"
    moved = tracker.update([ball(x1=40, confidence=.3)], 100, 125)
    assert moved["target"]["id"] == 1
    assert moved["target"]["confidence"] == .3


def test_default_acquisition_boundary():
    tracker = BallTracker()
    assert tracker.update([ball(confidence=.399)], 100, 0)["target"] is None
    assert tracker.update([ball(confidence=.405)], 100, 125)["target"] is not None


def test_fresh_ball_reacquires_on_frame_that_expires_old_track():
    tracker = BallTracker()
    first = tracker.update([ball(x1=10, confidence=.52)], 100, 0)
    assert first["target"]["id"] == 1
    result = tracker.update([ball(x1=70, confidence=.52)], 100, 625)
    assert result["target_lost_event"] is True
    assert result["target"]["id"] == 2
    assert result["target"]["direction"] == "right"
    assert tracker.update([ball(x1=70, confidence=.52)], 100, 750)["target_lost_event"] is False


@pytest.mark.parametrize("width,height", [(640, 360), (360, 640)])
def test_image_space_direction_ignores_preview_shape(width, height):
    for fraction, expected in ((.1, "left"), (.5, "center"), (.9, "right")):
        tracker = BallTracker()
        center = round(width * fraction)
        candidate = BallCandidate((center - 10, height // 2 - 10,
                                   center + 10, height // 2 + 10), .9)
        result = tracker.update([candidate], width, 0)
        assert result["target"]["direction"] == expected


def test_rejection_reasons_distinguish_low_confidence_and_association():
    tracker = BallTracker()
    low = tracker.update([ball(confidence=.26)], 100, 0)
    assert low["candidate_rejection_reason"] == "below_acquisition_threshold"
    assert low["target"] is None
    tracker.update([ball(confidence=.9)], 100, 125)
    below_retention = tracker.update([ball(confidence=.20)], 100, 250)
    assert below_retention["candidate_rejection_reason"] == "below_retention_threshold"
    assert below_retention["target"] is None
    mismatch = tracker.update([ball(x1=70, confidence=.9)], 100, 375)
    assert mismatch["candidate_rejection_reason"] == "association_mismatch"
    assert mismatch["consecutive_misses"] == 2


def test_expired_track_requires_two_nearby_low_confidence_frames_to_recover():
    tracker = BallTracker()
    assert tracker.update([ball(confidence=.9)], 100, 0)["target"]["id"] == 1
    first = tracker.update([ball(x1=12, confidence=.30)], 100, 600)
    assert first["target"] is None
    assert first["target_lost_event"]
    assert first["candidate_rejection_reason"] == "recovery_confirmation"
    second = tracker.update([ball(x1=12, confidence=.31)], 100, 725)
    assert second["target"]["id"] == 2
    assert second["target"]["fresh"] is True
    assert second["consecutive_misses"] == 0
