import asyncio
from threading import Event

from app.session_recorder import SessionRecorder


def test_slow_storage_does_not_block_submit_and_flush_preserves_order():
    entered, release = Event(), Event()
    writes = []

    class SlowStore:
        def record_frame(self, session_id, metadata):
            entered.set()
            release.wait(timeout=2)
            writes.append((session_id, metadata["frame_id"]))

    async def scenario():
        recorder = SessionRecorder(SlowStore(), capacity=2)
        recorder.start()
        assert recorder.submit("session", {"mode": "ball", "status": "tracking", "frame_id": 1})
        await asyncio.to_thread(entered.wait, 1)
        assert recorder.submit("session", {"mode": "ball", "status": "tracking", "frame_id": 2})
        assert recorder.submit("session", {"mode": "ball", "status": "tracking", "frame_id": 3})
        assert not recorder.submit("session", {"mode": "ball", "status": "tracking", "frame_id": 4})
        assert recorder.errors == 1
        assert writes == []
        release.set()
        await recorder.flush()
        await recorder.close()
        assert writes == [("session", 1), ("session", 2), ("session", 3)]
        assert recorder.last_write_ms is not None

    asyncio.run(scenario())


def test_failed_write_does_not_deadlock_flush():
    class BrokenStore:
        def record_frame(self, session_id, metadata):
            raise RuntimeError("disk failure")

    async def scenario():
        recorder = SessionRecorder(BrokenStore())
        recorder.start()
        assert recorder.submit("session", {"frame_id": 1})
        await recorder.flush()
        assert recorder.errors == 1
        await recorder.close()

    asyncio.run(scenario())
