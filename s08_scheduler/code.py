"""s08: durable heartbeats and claim-before-deliver scheduler (PA 3.0).

Run: python s08_scheduler/code.py
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path


# --- PA 3.0: durable schedule with coalescing and at-most-once uncertain ticks ---
@dataclass
class Job:
    id: str
    prompt: str
    next_due: float
    interval: float | None = None
    delivery_mode: str = "follow_up"
    status: str = "active"
    claims: int = 0


class Scheduler:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.jobs: dict[str, Job] = {}
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.jobs = {key: Job(**value) for key, value in raw.items()}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(
            {key: asdict(job) for key, job in self.jobs.items()}, sort_keys=True),
            encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self, prompt: str, due: float, interval: float | None = None,
            delivery_mode: str = "follow_up") -> Job:
        if interval is not None and interval <= 0:
            raise ValueError("interval must be positive")
        job = Job(f"job-{len(self.jobs) + 1:04d}", prompt, due, interval, delivery_mode)
        self.jobs[job.id] = job
        self._save()
        return job

    def claim_due(self, now: float) -> list[dict[str, str]]:
        deliveries: list[dict[str, str]] = []
        for job in sorted(self.jobs.values(), key=lambda item: item.id):
            if job.status != "active" or job.next_due > now:
                continue
            job.claims += 1
            if job.interval is None:
                job.status = "completed"
            else:
                # Coalesce all missed ticks into one delivery from "now".
                job.next_due = now + job.interval
            self._save()  # claim is durable before prompt enters the session queue
            deliveries.append({
                "job_id": job.id, "prompt": job.prompt,
                "delivery_mode": job.delivery_mode,
            })
        return deliveries


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "jobs.json"
        scheduler = Scheduler(path)
        once = scheduler.add("inspect benchmark", due=10.0)
        recurring = scheduler.add("check tests", due=5.0, interval=5.0)

        claimed = scheduler.claim_due(now=22.0)
        assert [item["job_id"] for item in claimed] == [once.id, recurring.id]
        restored = Scheduler(path)
        assert restored.claim_due(now=22.0) == []
        assert restored.jobs[once.id].status == "completed"
        print("[PASS] due ticks are durably claimed before delivery and not replayed after restart")

        assert restored.jobs[recurring.id].next_due == 27.0
        assert restored.jobs[recurring.id].claims == 1
        assert len(restored.claim_due(now=27.0)) == 1
        print("[PASS] recurring heartbeats coalesce missed ticks instead of building a backlog")


if __name__ == "__main__":
    main()
