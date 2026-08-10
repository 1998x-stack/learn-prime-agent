"""s04: asynchronous child admission and durable registry (PA 1.0).

Run: python s04_subagents/code.py
"""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Awaitable, Callable


# --- PA 1.0: admission handle is not a completion result ---
@dataclass(frozen=True)
class SpawnHandle:
    child_id: str
    name: str
    artifact_dir: str


@dataclass
class ChildRecord:
    child_id: str
    name: str
    prompt: str
    depth: int
    status: str = "admitted"
    result_file: str | None = None


Worker = Callable[[str], Awaitable[str]]


class ChildRegistry:
    def __init__(self, root: Path, max_depth: int = 1) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = root / "children.json"
        self.max_depth = max_depth
        self.records: dict[str, ChildRecord] = {}
        self.tasks: dict[str, asyncio.Task[None]] = {}

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(
            {k: asdict(v) for k, v in self.records.items()},
            ensure_ascii=False, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)

    def restore(self) -> None:
        if not self.path.exists():
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.records = {key: ChildRecord(**value) for key, value in raw.items()}

    async def spawn(self, prompt: str, name: str, depth: int, worker: Worker) -> SpawnHandle:
        if depth >= self.max_depth:
            raise ValueError("maximum recursion depth reached")
        if not name or any(record.name == name for record in self.records.values()):
            raise ValueError("child name must be non-empty and unique")
        child_id = f"sub-{len(self.records) + 1:04d}"
        artifact_dir = self.root / child_id
        artifact_dir.mkdir()
        record = ChildRecord(child_id, name, prompt, depth + 1)
        self.records[child_id] = record
        self._save()  # durable admission precedes task launch
        self.tasks[child_id] = asyncio.create_task(self._run(record, worker, artifact_dir))
        return SpawnHandle(child_id, name, str(artifact_dir))

    async def _run(self, record: ChildRecord, worker: Worker, directory: Path) -> None:
        record.status = "running"
        self._save()
        try:
            result = await worker(record.prompt)
            result_path = directory / "result.txt"
            result_path.write_text(result, encoding="utf-8")
            record.result_file = str(result_path)
            record.status = "completed"
        except Exception as exc:  # teaching registry records failure instead of losing child
            record.status = "failed"
            record.result_file = f"error:{type(exc).__name__}"
        self._save()

    async def wait_all(self) -> None:
        await asyncio.gather(*self.tasks.values())


async def demo() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        gate = asyncio.Event()

        async def worker(prompt: str) -> str:
            await gate.wait()
            return prompt.upper()

        registry = ChildRegistry(Path(tmp), max_depth=1)
        handle = await registry.spawn("review api", "reviewer", 0, worker)
        assert not hasattr(handle, "result")
        assert registry.records[handle.child_id].status == "admitted"
        print("[PASS] spawn returns a durable admission handle before child completion")

        try:
            await registry.spawn("recurse", "grandchild", 1, worker)
        except ValueError:
            pass
        else:
            raise AssertionError("depth limit was not enforced")
        gate.set()
        await registry.wait_all()

        restored = ChildRegistry(Path(tmp))
        restored.restore()
        record = restored.records[handle.child_id]
        assert record.status == "completed"
        assert Path(record.result_file or "").read_text() == "REVIEW API"
        print("[PASS] completed child lifecycle and result artifact survive registry restore")


if __name__ == "__main__":
    asyncio.run(demo())
