"""s10: bounded autonomous continuation and scoped quality gates (PA 3.2).

Run: python s10_autonomous/code.py
"""
from __future__ import annotations

import hashlib
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


# --- PA 3.2: continuation policy separates limits, gate evidence, and success ---
@dataclass(frozen=True)
class Limits:
    max_continuations: int
    max_turns: int
    max_tokens: int
    max_seconds: float


@dataclass
class RunState:
    continuations: int = 0
    turns: int = 0
    tokens: int = 0
    seconds: float = 0.0
    last_failed_fingerprint: str | None = None
    last_gate_output: str | None = None


Gate = Callable[[], tuple[bool, str]]


class AutonomousPolicy:
    def __init__(self, root: Path, limits: Limits) -> None:
        self.root = root
        self.limits = limits
        self.state = RunState()

    def fingerprint(self) -> str:
        digest = hashlib.sha256()
        for path in sorted(p for p in self.root.rglob("*") if p.is_file()):
            digest.update(str(path.relative_to(self.root)).encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def account_turn(self, tokens: int, seconds: float) -> None:
        self.state.turns += 1
        self.state.tokens += tokens
        self.state.seconds += seconds

    def _limit_reason(self) -> str | None:
        checks = (
            (self.state.continuations >= self.limits.max_continuations, "continuation_limit"),
            (self.state.turns >= self.limits.max_turns, "turn_limit"),
            (self.state.tokens >= self.limits.max_tokens, "token_limit"),
            (self.state.seconds >= self.limits.max_seconds, "time_limit"),
        )
        return next((reason for hit, reason in checks if hit), None)

    def decide(self, gate: Gate) -> dict[str, str]:
        reason = self._limit_reason()
        if reason:
            return {"action": "stop", "reason": reason, "success": "false"}
        current = self.fingerprint()
        if current == self.state.last_failed_fingerprint:
            self.state.continuations += 1
            return {
                "action": "continue", "reason": "workspace_unchanged_since_failed_gate",
                "evidence": self.state.last_gate_output or "gate failed",
            }
        passed, output = gate()
        if passed:
            return {"action": "gate_passed", "scope": "declared_gate", "evidence": output}
        self.state.last_failed_fingerprint = current
        self.state.last_gate_output = output[:500]
        self.state.continuations += 1
        return {"action": "continue", "reason": "gate_failed", "evidence": output[:500]}


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        artifact = root / "artifact.txt"
        artifact.write_text("broken", encoding="utf-8")
        calls = 0

        def gate() -> tuple[bool, str]:
            nonlocal calls
            calls += 1
            content = artifact.read_text(encoding="utf-8")
            return content == "ready", f"artifact={content}"

        policy = AutonomousPolicy(root, Limits(4, 8, 1000, 60.0))
        first = policy.decide(gate)
        second = policy.decide(gate)
        assert first["reason"] == "gate_failed"
        assert second["reason"] == "workspace_unchanged_since_failed_gate"
        assert calls == 1
        print("[PASS] unchanged workspace reuses failed-gate evidence instead of wasting a rerun")

        artifact.write_text("ready", encoding="utf-8")
        passed = policy.decide(gate)
        assert passed["action"] == "gate_passed" and passed["scope"] == "declared_gate"
        print("[PASS] changed workspace reruns the quality gate and reports scoped evidence")

        limited = AutonomousPolicy(root, Limits(1, 1, 10, 1.0))
        limited.account_turn(tokens=10, seconds=1.0)
        stopped = limited.decide(gate)
        assert stopped == {"action": "stop", "reason": "turn_limit", "success": "false"}
        print("[PASS] autonomous limits stop continuation without becoming task success")


if __name__ == "__main__":
    main()
