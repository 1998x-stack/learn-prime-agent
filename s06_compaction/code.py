"""s06: evidence-aware compaction and continuity capsule (PA 2.0).

Run: python s06_compaction/code.py
"""
from __future__ import annotations

from dataclasses import dataclass, field


# --- PA 2.0: compact old context while preserving evidence and recent turns ---
@dataclass(frozen=True)
class Message:
    role: str
    content: str
    tokens: int
    evidence: tuple[str, ...] = ()


@dataclass
class Capsule:
    facts: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    open_actions: list[str] = field(default_factory=list)

    def render(self) -> str:
        parts = ["CONTINUITY CAPSULE"]
        for label, values in (
            ("facts", self.facts), ("failures", self.failures),
            ("open", self.open_actions),
        ):
            parts.append(f"{label}: " + (" | ".join(values) if values else "none"))
        return "\n".join(parts)


class Compactor:
    def __init__(self, budget: int, keep_recent: int = 3) -> None:
        self.budget = budget
        self.keep_recent = keep_recent

    def compact(self, messages: list[Message]) -> tuple[list[Message], Capsule]:
        if sum(message.tokens for message in messages) <= self.budget:
            return list(messages), Capsule()
        old = messages[:-self.keep_recent]
        recent = messages[-self.keep_recent:]
        capsule = Capsule()
        for message in old:
            for item in message.evidence:
                if item.startswith("fact:"):
                    capsule.facts.append(item.removeprefix("fact:"))
                elif item.startswith("failure:"):
                    capsule.failures.append(item.removeprefix("failure:"))
                elif item.startswith("open:"):
                    capsule.open_actions.append(item.removeprefix("open:"))
        summary = Message("system", capsule.render(), tokens=30)
        compacted = [summary, *recent]
        if sum(message.tokens for message in compacted) > self.budget:
            raise ValueError("budget too small for capsule plus recent context")
        return compacted, capsule


def main() -> None:
    verbose = "large tool output " * 80
    messages = [
        Message("user", "migrate database", 20, ("fact:target schema=v3",)),
        Message("tool", verbose, 220, ("failure:migration test exit=1",)),
        Message("assistant", "investigating", 30, ("open:add missing index",)),
        Message("tool", "index added", 25),
        Message("assistant", "run focused test", 20),
        Message("tool", "focused test passed", 20),
    ]
    kernel_state = {"candidate_index": "users_email_idx"}
    compacted, capsule = Compactor(budget=120, keep_recent=3).compact(messages)
    assert sum(m.tokens for m in compacted) <= 120
    assert "target schema=v3" in capsule.facts
    assert "migration test exit=1" in capsule.failures
    assert verbose not in "\n".join(m.content for m in compacted)
    print("[PASS] compaction drops verbose history but preserves typed continuity evidence")

    assert compacted[-3:] == messages[-3:]
    assert kernel_state["candidate_index"] == "users_email_idx"
    print("[PASS] recent messages and external program state survive context compaction")


if __name__ == "__main__":
    main()
