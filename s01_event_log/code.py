"""s01: append-only session event log (PA 0.1).

Run: python s01_event_log/code.py
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator


# --- PA 0.1: durable append-only session events ---
@dataclass(frozen=True)
class Event:
    seq: int
    kind: str
    payload: dict[str, Any]


class EventLog:
    """JSONL event log: append+fsync first, then return the durable event."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._events = list(self.replay())
        self._next_seq = self._events[-1].seq + 1 if self._events else 1

    def append(self, kind: str, payload: dict[str, Any]) -> Event:
        if not kind.strip():
            raise ValueError("event kind must be non-empty")
        event = Event(self._next_seq, kind, payload)
        encoded = json.dumps(asdict(event), ensure_ascii=False, sort_keys=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self._events.append(event)
        self._next_seq += 1
        return event

    def replay(self) -> Iterator[Event]:
        if not self.path.exists():
            return
        lines = self.path.read_text(encoding="utf-8").splitlines()
        previous = 0
        for index, line in enumerate(lines):
            try:
                raw = json.loads(line)
                event = Event(
                    seq=int(raw["seq"]), kind=str(raw["kind"]),
                    payload=dict(raw["payload"]),
                )
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                if index == len(lines) - 1:
                    break  # crash may leave one torn tail record
                raise ValueError(f"corrupt committed event at line {index + 1}")
            if event.seq != previous + 1:
                raise ValueError(f"non-contiguous sequence at {event.seq}")
            previous = event.seq
            yield event

    def transcript(self) -> list[Event]:
        return list(self._events)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "session.jsonl"
        log = EventLog(path)
        log.append("user", {"text": "ship the migration"})
        log.append("assistant", {"text": "starting audit"})
        log.append("tool", {"name": "check", "exit_code": 1})

        restored = EventLog(path)
        assert [e.seq for e in restored.transcript()] == [1, 2, 3]
        assert restored.transcript()[-1].payload["exit_code"] == 1
        print("[PASS] append-only replay restores ordered session events")

        with path.open("a", encoding="utf-8") as stream:
            stream.write('{"seq": 4, "kind": "assistant"')
        recovered = EventLog(path)
        assert len(recovered.transcript()) == 3
        recovered.append("recovery", {"reason": "ignored torn tail"})
        assert recovered.transcript()[-1].seq == 4
        print("[PASS] a torn final JSONL record is ignored without hiding earlier corruption")


if __name__ == "__main__":
    main()
