"""s03: typed kernel-to-host request bridge (PA 0.3).

Run: python s03_host_bridge/code.py
"""
from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable


# --- PA 0.3: typed host request envelope and authoritative dispatcher ---
@dataclass(frozen=True)
class Request:
    id: str
    type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class Response:
    request_id: str
    ok: bool
    result: dict[str, Any] | None = None
    error: str | None = None


Validator = Callable[[dict[str, Any]], None]
Handler = Callable[[dict[str, Any]], dict[str, Any]]


class HostBridge:
    """The host validates requests and owns durable state transitions."""

    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path
        self.handlers: dict[str, tuple[Validator, Handler]] = {}
        self.published: list[dict[str, Any]] = []

    def register(self, request_type: str, validator: Validator, handler: Handler) -> None:
        if request_type in self.handlers:
            raise ValueError(f"duplicate handler: {request_type}")
        self.handlers[request_type] = (validator, handler)

    def dispatch(self, request: Request) -> Response:
        pair = self.handlers.get(request.type)
        if pair is None:
            return Response(request.id, False, error=f"unsupported request: {request.type}")
        validator, handler = pair
        try:
            validator(request.payload)
            result = handler(request.payload)
            # Persist before publishing the observable completion event.
            self.state_path.write_text(
                json.dumps(result, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            self.published.append({"type": request.type, "result": result})
            return Response(request.id, True, result=result)
        except (TypeError, ValueError) as exc:
            return Response(request.id, False, error=str(exc))


def require_goal(payload: dict[str, Any]) -> None:
    if set(payload) != {"objective"} or not isinstance(payload["objective"], str):
        raise ValueError("goal.create expects one string field: objective")
    if not payload["objective"].strip():
        raise ValueError("objective must be non-empty")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "goal.json"
        bridge = HostBridge(path)
        bridge.register(
            "goal.create", require_goal,
            lambda p: {"status": "active", "objective": p["objective"]},
        )
        good = bridge.dispatch(Request("req-1", "goal.create", {"objective": "ship"}))
        assert good.ok and path.exists()
        assert bridge.published[-1]["result"] == json.loads(path.read_text())
        print("[PASS] typed request persists host-owned state before publishing success")

        bad = bridge.dispatch(Request("req-2", "goal.create", {"objective": 7}))
        unknown = bridge.dispatch(Request("req-3", "provider.call", {}))
        assert not bad.ok and not unknown.ok
        assert len(bridge.published) == 1
        print("[PASS] invalid schemas and unknown request types fail closed")


if __name__ == "__main__":
    main()
