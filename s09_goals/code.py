"""s09: durable explicit goals and honest completion (PA 3.1).

Run: python s09_goals/code.py
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


# --- PA 3.1: persistent objective, accounting, and evidence-bound completion ---
@dataclass
class Goal:
    objective: str
    requirements: list[str]
    status: str = "active"
    tokens_used: int = 0
    elapsed_seconds: float = 0.0
    continuations: int = 0
    token_budget: int | None = None
    evidence: dict[str, str] = field(default_factory=dict)


class GoalStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.goal: Goal | None = None
        if path.exists():
            self.goal = Goal(**json.loads(path.read_text(encoding="utf-8")))

    def _save(self) -> None:
        if self.goal is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self.goal), sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)

    def create(self, objective: str, requirements: list[str],
               token_budget: int | None = None) -> Goal:
        if self.goal and self.goal.status == "active":
            raise RuntimeError("an active goal already exists")
        if not objective.strip() or not requirements:
            raise ValueError("goal needs an objective and explicit requirements")
        self.goal = Goal(objective, requirements, token_budget=token_budget)
        self._save()
        return self.goal

    def account_turn(self, tokens: int, seconds: float) -> str:
        if not self.goal or self.goal.status != "active":
            raise RuntimeError("no active goal")
        self.goal.tokens_used += tokens
        self.goal.elapsed_seconds += seconds
        self.goal.continuations += 1
        if self.goal.token_budget is not None and self.goal.tokens_used >= self.goal.token_budget:
            self.goal.status = "budget_limited"
        self._save()
        return self.goal.status

    def record_evidence(self, requirement: str, evidence: str) -> None:
        if not self.goal or requirement not in self.goal.requirements:
            raise KeyError(requirement)
        if not evidence.strip():
            raise ValueError("evidence must be concrete")
        self.goal.evidence[requirement] = evidence
        self._save()

    def complete(self) -> None:
        if not self.goal or self.goal.status != "active":
            raise RuntimeError("only an active goal can complete")
        missing = [r for r in self.goal.requirements if r not in self.goal.evidence]
        if missing:
            raise RuntimeError(f"completion evidence missing: {missing}")
        self.goal.status = "complete"
        self._save()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "goal.json"
        store = GoalStore(path)
        store.create("ship release", ["tests pass", "artifact exists"], token_budget=100)
        store.account_turn(tokens=40, seconds=3.0)
        restored = GoalStore(path)
        assert restored.goal and restored.goal.objective == "ship release"
        assert restored.goal.continuations == 1
        print("[PASS] explicit goal and usage accounting survive turn and process boundaries")

        restored.record_evidence("tests pass", "verify_all exit=0")
        try:
            restored.complete()
        except RuntimeError:
            pass
        else:
            raise AssertionError("goal completed without all evidence")
        restored.record_evidence("artifact exists", "dist/app.whl sha256=abc")
        restored.complete()
        assert restored.goal.status == "complete"
        print("[PASS] goal completes only after every named requirement has evidence")

        limited = GoalStore(Path(tmp) / "limited.json")
        limited.create("large migration", ["done"], token_budget=50)
        assert limited.account_turn(50, 5.0) == "budget_limited"
        assert limited.goal.status != "complete"
        print("[PASS] reaching a token limit stops continuation without claiming success")


if __name__ == "__main__":
    main()
