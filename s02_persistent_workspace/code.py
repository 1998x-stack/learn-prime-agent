"""s02: persistent program workspace with bounded output (PA 0.2).

Run: python s02_persistent_workspace/code.py
"""
from __future__ import annotations

import ast
import json
import os
import tempfile
from pathlib import Path
from typing import Any


# --- PA 0.2: persistent, deliberately restricted teaching workspace ---
ALLOWED_NODES = {
    ast.Module, ast.Assign, ast.Expr, ast.Name, ast.Load, ast.Store, ast.Constant,
    ast.List, ast.Tuple, ast.Dict, ast.Set, ast.BinOp, ast.UnaryOp, ast.Add,
    ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.USub,
    ast.Call, ast.keyword, ast.ListComp, ast.comprehension, ast.Compare,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.IfExp,
}
SAFE_FUNCTIONS = {"len": len, "sum": sum, "min": min, "max": max, "sorted": sorted}


class Workspace:
    """Small JSON-persisted namespace; not a general Python sandbox."""

    def __init__(self, path: Path, output_limit: int = 120) -> None:
        self.path = path
        self.output_limit = output_limit
        self.values: dict[str, Any] = {}
        if path.exists():
            self.values = json.loads(path.read_text(encoding="utf-8"))

    def _validate(self, tree: ast.AST) -> None:
        for node in ast.walk(tree):
            if type(node) not in ALLOWED_NODES:
                raise ValueError(f"syntax {type(node).__name__} is not allowed")
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.func.id not in SAFE_FUNCTIONS:
                    raise ValueError("only allowlisted pure functions may be called")
            if isinstance(node, ast.Name) and node.id.startswith("__"):
                raise ValueError("dunder names are not allowed")

    def _save(self) -> None:
        encoded = json.dumps(self.values, ensure_ascii=False, sort_keys=True)
        json.loads(encoded)  # reject non-JSON values before replacing the snapshot
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(encoded, encoding="utf-8")
        os.replace(tmp, self.path)

    def execute(self, source: str) -> str:
        tree = ast.parse(source, mode="exec")
        self._validate(tree)
        scope = {**SAFE_FUNCTIONS, **self.values}
        result: Any = None
        body = list(tree.body)
        if body and isinstance(body[-1], ast.Expr):
            expression = ast.Expression(body.pop().value)
            if body:
                exec(compile(ast.Module(body=body, type_ignores=[]), "<workspace>", "exec"),
                     {"__builtins__": {}}, scope)
            result = eval(compile(expression, "<workspace>", "eval"),
                          {"__builtins__": {}}, scope)
        else:
            exec(compile(tree, "<workspace>", "exec"), {"__builtins__": {}}, scope)
        self.values = {k: v for k, v in scope.items() if k not in SAFE_FUNCTIONS}
        self._save()
        rendered = repr(result)
        return rendered if len(rendered) <= self.output_limit else rendered[: self.output_limit] + "…"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "workspace.json"
        first = Workspace(path, output_limit=30)
        assert first.execute("numbers = [3, 1, 4, 1, 5]") == "None"
        assert first.execute("sum(numbers)") == "14"

        restored = Workspace(path, output_limit=30)
        assert restored.execute("sorted(numbers)") == "[1, 1, 3, 4, 5]"
        print("[PASS] program variables survive turns and workspace reconstruction")

        assert restored.execute("numbers * 20").endswith("…")
        for dangerous in ("import os", "numbers.__class__", "open('x')"):
            try:
                restored.execute(dangerous)
            except ValueError:
                pass
            else:
                raise AssertionError(f"dangerous expression accepted: {dangerous}")
        print("[PASS] output is bounded and non-allowlisted syntax fails closed")


if __name__ == "__main__":
    main()
