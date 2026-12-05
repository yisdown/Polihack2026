"""Local SQLite sessions containing detection metadata, never camera images."""

from contextlib import contextmanager
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import mean, median
from threading import Lock
from time import time
from uuid import uuid4
import sqlite3


class SessionNotFound(LookupError):
    pass


class SessionFinished(ValueError):
    pass


class SessionStore:
    def __init__(self, path, clock=time):
        self.path = Path(path)
        self.clock = clock
        self._initialized = False
        self._init_lock = Lock()

    def _now_ms(self):
        return int(self.clock() * 1000)

    def _ensure(self):
        if self._initialized:
            return
        with self._init_lock:
            if self._initialized:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=5)
            try:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        started_at_ms INTEGER NOT NULL,
                        ended_at_ms INTEGER,
                        last_mode TEXT
                    );
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL REFERENCES sessions(id),
                        at_ms INTEGER NOT NULL,
                        kind TEXT NOT NULL,
                        mode TEXT,
                        status TEXT,
                        frame_id INTEGER,
                        target_present INTEGER,
                        ball_present INTEGER,
                        confidence REAL,
                        processing_ms REAL,
                        lost_event INTEGER,
                        outcome TEXT
                    );
                    CREATE INDEX IF NOT EXISTS events_session_idx
                    ON events(session_id, id);
                """)
                # Existing local sessions keep their data; new diagnostics columns
                # are added in place and remain null for earlier recordings.
                columns = {row[1] for row in connection.execute("PRAGMA table_info(events)")}
                for name, kind in (("received_at_ms", "INTEGER"), ("candidate_count", "INTEGER"),
                                   ("max_candidate_confidence", "REAL"),
                                   ("candidate_rejection_reason", "TEXT")):
                    if name not in columns:
                        connection.execute(f"ALTER TABLE events ADD COLUMN {name} {kind}")
                connection.commit()
            finally:
                connection.close()
            self._initialized = True

    @contextmanager
    def _connection(self):
        self._ensure()
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _session(connection, session_id):
        row = connection.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise SessionNotFound("Session not found")
        return row

    def create(self):
        session_id = uuid4().hex
        started = self._now_ms()
        with self._connection() as connection:
            connection.execute("INSERT INTO sessions(id, started_at_ms) VALUES(?, ?)",
                               (session_id, started))
        return {"id": session_id, "started_at_ms": started, "status": "active"}

    def record_frame(self, session_id, result):
        mode = result["mode"]
        if mode not in {"ball", "goal", "aim"}:
            raise ValueError("Invalid vision mode")
        now = self._now_ms()
        target = result.get("target")
        ball = result.get("ball_target")
        confidence = (target or {}).get("confidence")
        if mode == "aim":
            confidence = (ball or {}).get("confidence")
        with self._connection() as connection:
            session = self._session(connection, session_id)
            if session["ended_at_ms"] is not None:
                raise SessionFinished("Session already finished")
            if session["last_mode"] != mode:
                connection.execute("INSERT INTO events(session_id, at_ms, kind, mode) VALUES(?, ?, 'mode_change', ?)",
                                   (session_id, now, mode))
                connection.execute("UPDATE sessions SET last_mode=? WHERE id=?", (mode, session_id))
            connection.execute("""
                INSERT INTO events(session_id, at_ms, kind, mode, status, frame_id,
                                   target_present, ball_present, confidence,
                                   processing_ms, lost_event, received_at_ms,
                                   candidate_count, max_candidate_confidence, candidate_rejection_reason)
                VALUES(?, ?, 'frame', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (session_id, now, mode, result["status"], result["frame_id"],
                  int(target is not None), int(ball is not None) if mode == "aim" else None,
                  confidence, result["processing_ms"],
                  int(bool(result.get("target_lost_event"))), result.get("received_at_ms"),
                  result.get("candidate_count"), result.get("max_candidate_confidence"),
                  result.get("candidate_rejection_reason")))

    def record_attempt(self, session_id, outcome):
        if outcome not in {"success", "miss"}:
            raise ValueError("Outcome must be success or miss")
        with self._connection() as connection:
            self._session(connection, session_id)
            connection.execute("INSERT INTO events(session_id, at_ms, kind, outcome) VALUES(?, ?, 'attempt', ?)",
                               (session_id, self._now_ms(), outcome))
        return self.get(session_id)

    def finish(self, session_id):
        with self._connection() as connection:
            self._session(connection, session_id)
            connection.execute("UPDATE sessions SET ended_at_ms=? WHERE id=? AND ended_at_ms IS NULL",
                               (self._now_ms(), session_id))
        return self.get(session_id)

    def get(self, session_id):
        with self._connection() as connection:
            session = self._session(connection, session_id)
            events = connection.execute("SELECT * FROM events WHERE session_id=? ORDER BY id",
                                        (session_id,)).fetchall()
        return self._summary(session, events)

    def list(self, limit=50):
        with self._connection() as connection:
            sessions = connection.execute("SELECT * FROM sessions ORDER BY started_at_ms DESC LIMIT ?",
                                          (max(1, min(int(limit), 100)),)).fetchall()
            results = []
            for session in sessions:
                events = connection.execute("SELECT * FROM events WHERE session_id=? ORDER BY id",
                                            (session["id"],)).fetchall()
                results.append(self._summary(session, events))
        return results

    def _summary(self, session, events):
        frames = [event for event in events if event["kind"] == "frame"]
        attempts = [event for event in events if event["kind"] == "attempt"]
        processing = sorted(event["processing_ms"] for event in frames
                            if event["processing_ms"] is not None)
        confidences = [event["confidence"] for event in frames if event["confidence"] is not None]
        target_frames = sum(event["target_present"] for event in frames)
        aim_frames = [event for event in frames if event["mode"] == "aim"]
        measured_ball_frames = [event for event in frames if event["mode"] in {"ball", "aim"}
                                and event["candidate_count"] is not None]
        received = [event["received_at_ms"] for event in frames if event["received_at_ms"] is not None]
        receive_gaps = sorted(later - earlier for earlier, later in zip(received, received[1:]))
        rejections = Counter(event["candidate_rejection_reason"] for event in measured_ball_frames
                             if event["candidate_rejection_reason"])
        acquisitions, alignments = [], []
        epoch_start = session["started_at_ms"]
        first_mode = True
        acquired_at = None
        aligned = False
        modes = []
        for event in events:
            if event["kind"] == "mode_change":
                if not first_mode:
                    epoch_start = event["at_ms"]
                first_mode = False
                acquired_at = None
                aligned = False
                modes.append(event["mode"])
            elif event["kind"] == "frame":
                if event["target_present"] and acquired_at is None:
                    acquired_at = event["at_ms"]
                    acquisitions.append(max(0, acquired_at - epoch_start))
                if event["status"] == "aligned" and acquired_at is not None and not aligned:
                    alignments.append(max(0, event["at_ms"] - acquired_at))
                    aligned = True
        successes = sum(event["outcome"] == "success" for event in attempts)
        ended = session["ended_at_ms"]
        return {
            "id": session["id"], "status": "finished" if ended is not None else "active",
            "started_at_ms": session["started_at_ms"], "ended_at_ms": ended,
            "duration_ms": max(0, (ended if ended is not None else self._now_ms()) - session["started_at_ms"]),
            "modes": modes, "mode_changes": max(0, len(modes) - 1),
            "processed_frames": len(frames), "tracked_frames": target_frames,
            "tracking_availability": round(target_frames / len(frames), 4) if frames else None,
            "ball_candidate_frame_share": (round(sum(event["candidate_count"] > 0 for event in measured_ball_frames)
                                                 / len(measured_ball_frames), 4) if measured_ball_frames else None),
            "ball_no_candidate_frames": (sum(event["candidate_count"] == 0 for event in measured_ball_frames)
                                         if measured_ball_frames else None),
            "ball_candidate_rejections": dict(rejections),
            "median_server_receive_gap_ms": round(median(receive_gaps), 1) if receive_gaps else None,
            "p95_server_receive_gap_ms": receive_gaps[ceil(.95 * len(receive_gaps)) - 1] if receive_gaps else None,
            "aim_ball_availability": (round(sum(event["ball_present"] for event in aim_frames) / len(aim_frames), 4)
                                      if aim_frames else None),
            "average_acquisition_ms": round(mean(acquisitions), 1) if acquisitions else None,
            "average_alignment_ms": round(mean(alignments), 1) if alignments else None,
            "average_confidence": round(mean(confidences), 4) if confidences else None,
            "target_losses": sum(event["lost_event"] for event in frames),
            "median_processing_ms": round(median(processing), 1) if processing else None,
            "p95_processing_ms": round(processing[ceil(.95 * len(processing)) - 1], 1) if processing else None,
            "attempts": len(attempts), "successful_shots": successes,
            "missed_shots": len(attempts) - successes,
            "shot_accuracy": round(successes / len(attempts), 4) if attempts else None,
        }
