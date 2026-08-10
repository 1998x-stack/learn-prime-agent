"""s05: direct messages and retained child sessions (PA 1.1).

Run: python s05_agent_messages/code.py
"""
from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal


# --- PA 1.1: family-scoped direct delivery with explicit busy semantics ---
DeliveryMode = Literal["auto", "steer", "follow_up"]


@dataclass(frozen=True)
class Message:
    id: str
    sender: str
    receiver: str
    text: str


@dataclass
class Agent:
    name: str
    family: str
    busy: bool = False
    lifecycle: str = "running"
    inbox: list[Message] = field(default_factory=list)
    follow_ups: list[Message] = field(default_factory=list)


class Router:
    def __init__(self, journal: Path, max_pending: int = 4) -> None:
        self.journal = journal
        self.max_pending = max_pending
        self.agents: dict[str, Agent] = {}
        self.counter = 0

    def register(self, agent: Agent) -> None:
        if agent.name in self.agents:
            raise ValueError("agent name must be unique")
        self.agents[agent.name] = agent

    def send(self, sender: str, receiver: str, text: str,
             mode: DeliveryMode = "auto") -> dict[str, str]:
        source, target = self.agents[sender], self.agents[receiver]
        if source.family != target.family:
            raise PermissionError("messages are restricted to the session family")
        if not text or len(text) > 200:
            raise ValueError("message must contain 1..200 characters")
        if len(target.follow_ups) >= self.max_pending:
            raise OverflowError("receiver pending queue is full")
        self.counter += 1
        message = Message(f"msg-{self.counter:04d}", sender, receiver, text)
        effective = mode
        if mode == "auto":
            effective = "steer" if target.busy else "follow_up"
        if effective == "steer":
            target.inbox.append(message)
            status = "delivered"
        else:
            target.follow_ups.append(message)
            status = "queued"
        self._persist(message, effective, status)
        return {"id": message.id, "deliveryStatus": status, "mode": effective}

    def _persist(self, message: Message, mode: str, status: str) -> None:
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        with self.journal.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(
                {"message": asdict(message), "mode": mode, "status": status},
                ensure_ascii=False, sort_keys=True) + "\n")

    def become_idle(self, name: str) -> None:
        agent = self.agents[name]
        agent.busy = False
        agent.inbox.extend(agent.follow_ups)
        agent.follow_ups.clear()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        router = Router(Path(tmp) / "messages.jsonl")
        router.register(Agent("parent", family="tree-1"))
        router.register(Agent("reviewer", family="tree-1", busy=True))
        router.register(Agent("retained", family="tree-1", lifecycle="completed"))
        router.register(Agent("stranger", family="tree-2"))

        busy = router.send("parent", "reviewer", "check the new diff")
        idle = router.send("parent", "retained", "revisit the API", mode="auto")
        assert busy == {"id": "msg-0001", "deliveryStatus": "delivered", "mode": "steer"}
        assert idle["deliveryStatus"] == "queued"
        assert router.agents["retained"].lifecycle == "completed"
        print("[PASS] auto steers busy agents and queues follow-up for idle retained children")

        router.become_idle("retained")
        assert router.agents["retained"].inbox[-1].text == "revisit the API"
        try:
            router.send("parent", "stranger", "cross family")
        except PermissionError:
            pass
        else:
            raise AssertionError("cross-family message was accepted")
        lines = Path(tmp, "messages.jsonl").read_text().splitlines()
        assert len(lines) == 2
        print("[PASS] queued delivery is durable and family scope fails closed")


if __name__ == "__main__":
    main()
