"""Per-client monotonic frame admission with explicit retry timing."""


class FrameRateLimiter:
    def __init__(self, fps: int):
        if fps <= 0:
            raise ValueError("FPS must be positive")
        self.interval_ms = 1000 / fps
        self.next_allowed_ms = 0.0

    def remaining_ms(self, now_ms: float) -> float:
        return max(0.0, self.next_allowed_ms - now_ms)

    def admit(self, now_ms: float) -> bool:
        if self.remaining_ms(now_ms) > 0:
            return False
        self.next_allowed_ms = now_ms + self.interval_ms
        return True
