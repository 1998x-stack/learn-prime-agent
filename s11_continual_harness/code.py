"""s11: evidence-backed supplemental harness refinement (PA 4.0).

Run: python s11_continual_harness/code.py
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal


# --- PA 4.0: immutable base + small, evidenced, reversible supplemental edits ---
Kind = Literal["prompt", "memory", "skill", "subagent"]
KINDS = {"prompt", "memory", "skill", "subagent"}


@dataclass(frozen=True)
class Entry:
    kind: Kind
    id: str
    title: str
    content: str


@dataclass(frozen=True)
class Change:
    operation: Literal["upsert", "delete"]
    kind: Kind
    id: str
    title: str = ""
    content: str = ""


@dataclass
class Refinement:
    id: str
    trigger: str
    evidence: list[str]
    changes: list[dict]
    before: dict
    after: dict
    outcome: str = "pending"


class Harness:
    def __init__(self, path: Path, base_prompt: str) -> None:
        self.path = path
        self.base_prompt = base_prompt
        self.entries: dict[str, dict[str, Entry]] = {kind: {} for kind in KINDS}
        self.refinements: list[Refinement] = []
        if path.exists():
            self._load()

    def _snapshot_entries(self) -> dict:
        return {
            kind: {key: asdict(value) for key, value in sorted(items.items())}
            for kind, items in sorted(self.entries.items())
        }

    def _restore_entries(self, snapshot: dict) -> None:
        self.entries = {
            kind: {key: Entry(**value) for key, value in items.items()}
            for kind, items in snapshot.items()
        }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "entries": self._snapshot_entries(),
            "refinements": [asdict(item) for item in self.refinements],
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)

    def _load(self) -> None:
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1:
            raise ValueError("unsupported harness schema")
        self._restore_entries(payload["entries"])
        self.refinements = [Refinement(**item) for item in payload["refinements"]]

    def refine(self, trigger: str, evidence: list[str], changes: list[Change]) -> Refinement:
        if not trigger.strip() or not evidence or any(not item.strip() for item in evidence):
            raise ValueError("refinement requires a trigger and concrete evidence")
        if not 1 <= len(changes) <= 3:
            raise ValueError("one refinement may contain only 1..3 focused changes")
        before = self._snapshot_entries()
        for change in changes:
            if change.kind not in KINDS:
                raise ValueError(f"unknown harness kind: {change.kind}")
            if change.operation == "delete":
                self.entries[change.kind].pop(change.id, None)
            else:
                if not change.title.strip() or not change.content.strip():
                    raise ValueError("upsert needs title and content")
                self.entries[change.kind][change.id] = Entry(
                    change.kind, change.id, change.title, change.content)
        refinement = Refinement(
            id=f"refine-{len(self.refinements) + 1:04d}",
            trigger=trigger, evidence=list(evidence),
            changes=[asdict(change) for change in changes],
            before=before, after=self._snapshot_entries(),
        )
        self.refinements.append(refinement)
        self._save()
        return refinement

    def record_outcome(self, refinement_id: str, outcome: str) -> None:
        item = next(r for r in self.refinements if r.id == refinement_id)
        item.outcome = outcome
        self._save()

    def rollback(self, refinement_id: str) -> None:
        item = next(r for r in self.refinements if r.id == refinement_id)
        self._restore_entries(copy.deepcopy(item.before))
        item.outcome = "rolled_back"
        self._save()

    def assembled_prompt(self) -> str:
        supplemental = [
            entry.content for kind in sorted(self.entries)
            for entry in self.entries[kind].values()
        ]
        return self.base_prompt + ("\n\nSUPPLEMENTAL:\n" + "\n".join(supplemental)
                                   if supplemental else "")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "harness.json"
        base = "Never claim success without evidence."
        harness = Harness(path, base)
        refinement = harness.refine(
            "integration gate failed",
            ["gate output: batch overflow at size=4", "limit documented as 2"],
            [Change("upsert", "memory", "batch-limit", "Batch limit",
                    "Use batch_size=2 for this service.")],
        )
        assert harness.base_prompt == base
        assert "batch_size=2" in harness.assembled_prompt()
        assert refinement.before != refinement.after
        print("[PASS] evidence-backed refinement changes only supplemental harness state")

        restored = Harness(path, base)
        restored.record_outcome(refinement.id, "retry passed")
        assert restored.refinements[0].outcome == "retry passed"
        restored.rollback(refinement.id)
        assert restored.base_prompt == base
        assert "batch_size=2" not in restored.assembled_prompt()
        assert restored.refinements[0].outcome == "rolled_back"
        print("[PASS] before/after snapshots persist and rollback restores the prior harness")

        try:
            restored.refine("vague", [], [Change("delete", "memory", "x")])
        except ValueError:
            pass
        else:
            raise AssertionError("evidence-free refinement was accepted")
        print("[PASS] evidence-free or broad refinement requests fail closed")


if __name__ == "__main__":
    main()
