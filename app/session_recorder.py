"""Bounded, ordered metadata writer outside the vision response path."""

import asyncio
from time import monotonic


class SessionRecorder:
    def __init__(self, store, capacity=256):
        self.store = store
        self.queue = asyncio.Queue(maxsize=capacity)
        self.task = None
        self.errors = 0
        self.last_write_ms = None

    def start(self):
        self.task = asyncio.create_task(self._run())

    def submit(self, session_id, result):
        # Only the fields used by SessionStore are retained; no camera image enters the queue.
        metadata = {key: result.get(key) for key in
                    ("mode", "status", "frame_id", "target", "ball_target", "processing_ms", "target_lost_event",
                     "received_at_ms", "candidate_count", "max_candidate_confidence", "candidate_rejection_reason")}
        try:
            self.queue.put_nowait((session_id, metadata))
            return True
        except asyncio.QueueFull:
            self.errors += 1
            return False

    async def _run(self):
        while True:
            item = await self.queue.get()
            try:
                if item is None:
                    return
                started = monotonic()
                try:
                    await asyncio.to_thread(self.store.record_frame, *item)
                except Exception:
                    # A failed analytics write must not kill the worker or deadlock flush().
                    self.errors += 1
                self.last_write_ms = round((monotonic() - started) * 1000, 1)
            finally:
                self.queue.task_done()

    async def flush(self):
        await self.queue.join()

    async def close(self):
        if self.task is None:
            return
        await self.queue.put(None)
        await self.task
        self.task = None
