"""s07: daemon-style worker ownership, detach, lease recovery (PA 2.1).

Run: python s07_daemon_recovery/code.py
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


# --- PA 2.1: the resident worker, not the terminal client, owns execution ---
@dataclass
class Lease:
    owner: str
    generation: int
    expires_at: float


@dataclass
class WorkerState:
    session_id: str
    queue: list[str] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)
    attached_clients: list[str] = field(default_factory=list)


class Worker:
    def __init__(self, directory: Path, worker_id: str,
                 now: float, lease_seconds: float = 10.0) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.state_path = directory / "worker-state.json"
        self.lease_path = directory / "lease.json"
        self.worker_id = worker_id
        self.lease_seconds = lease_seconds
        self.state = self._load_state()
        self.lease = self._claim(now)

    def _load_state(self) -> WorkerState:
        if not self.state_path.exists():
            return WorkerState(session_id=self.directory.name)
        return WorkerState(**json.loads(self.state_path.read_text(encoding="utf-8")))

    def _claim(self, now: float) -> Lease:
        previous: Lease | None = None
        if self.lease_path.exists():
            previous = Lease(**json.loads(self.lease_path.read_text(encoding="utf-8")))
        if previous and previous.expires_at > now and previous.owner != self.worker_id:
            raise RuntimeError(f"live lease owned by {previous.owner}")
        generation = (previous.generation + 1) if previous else 1
        lease = Lease(self.worker_id, generation, now + self.lease_seconds)
        self._atomic_write(self.lease_path, asdict(lease))
        return lease

    def _atomic_write(self, path: Path, payload: dict) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        os.replace(tmp, path)

    def _save(self) -> None:
        self._atomic_write(self.state_path, asdict(self.state))

    def attach(self, client_id: str) -> None:
        if client_id not in self.state.attached_clients:
            self.state.attached_clients.append(client_id)
            self._save()

    def detach(self, client_id: str) -> None:
        if client_id in self.state.attached_clients:
            self.state.attached_clients.remove(client_id)
            self._save()

    def enqueue(self, task: str) -> None:
        self.state.queue.append(task)
        self._save()

    def process_one(self) -> str | None:
        if not self.state.queue:
            return None
        task = self.state.queue.pop(0)
        self.state.completed.append(task)
        self._save()
        return task


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "session-1"
        worker = Worker(root, "worker-a", now=0.0)
        worker.attach("terminal-1")
        worker.enqueue("run integration audit")
        worker.detach("terminal-1")
        assert worker.state.attached_clients == []
        assert worker.process_one() == "run integration audit"
        print("[PASS] detached client does not stop the resident worker or its queue")

        try:
            Worker(root, "worker-b", now=5.0)
        except RuntimeError:
            pass
        else:
            raise AssertionError("live worker lease was stolen")
        recovered = Worker(root, "worker-b", now=11.0)
        assert recovered.lease.generation == 2
        assert recovered.state.completed == ["run integration audit"]
        assert recovered.process_one() is None
        print("[PASS] expired lease recovery restores state without replaying completed work")


if __name__ == "__main__":
    main()
