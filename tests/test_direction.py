import unittest

from app.guidance.direction import DirectionTracker, clamp_pan, direction_for_pan


class DirectionTests(unittest.TestCase):
    def test_left_center_right_and_boundaries(self):
        self.assertEqual(direction_for_pan(-0.151), "left")
        self.assertEqual(direction_for_pan(-0.15), "center")
        self.assertEqual(direction_for_pan(0), "center")
        self.assertEqual(direction_for_pan(0.15), "center")
        self.assertEqual(direction_for_pan(0.151), "right")

    def test_clamping(self):
        self.assertEqual(clamp_pan(-3), -1)
        self.assertEqual(clamp_pan(0.5), 0)
        self.assertEqual(clamp_pan(4), 1)

    def test_confidence_and_missing(self):
        tracker = DirectionTracker()
        self.assertIsNone(tracker.update(0.1, 0.44, 0))
        self.assertEqual(tracker.update(0.1, 0.45, 10).direction, "left")
        self.assertIsNone(tracker.update(None, 0.9, 20))
        self.assertIsNone(tracker.current(20))

    def test_smoothing_and_hysteresis(self):
        tracker = DirectionTracker(alpha=0.5)
        self.assertEqual(tracker.update(0.3, 0.9, 0).direction, "left")
        result = tracker.update(0.5, 0.9, 1)
        self.assertAlmostEqual(result.pan, -0.2)
        self.assertEqual(result.direction, "left")
        self.assertEqual(tracker.update(0.5, 0.9, 2).direction, "center")

    def test_stale(self):
        tracker = DirectionTracker(stale_timeout_ms=500)
        tracker.update(0.9, 0.9, 100)
        self.assertIsNotNone(tracker.current(600))
        self.assertIsNone(tracker.current(601))


if __name__ == "__main__":
    unittest.main()
