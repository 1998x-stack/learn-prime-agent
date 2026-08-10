# learn-prime-agent — Long-Running + Self-Improving Agent From Scratch

Progressive 13-module Chinese tutorial (s00–s12) inspired by Prime Agent's RLM,
long-running runtime, and Continual Harness. `versions.md` is the source of truth.

## Architecture

Every `code.py` is self-contained. Runtime dependencies across chapters are
forbidden; later chapters reimplement the mechanisms they need.

```text
s01 event log → s02 persistent workspace → s03 host bridge
→ s04 subagents → s05 messages → s06 compaction → s07 recovery
→ s08 scheduler → s09 goals → s10 autonomous policy
→ s11 continual harness → s12 comprehensive loop
```

## Commands

```bash
python s01_event_log/code.py
python s12_self_improving/code.py
# scripts/verify_all.py is planned but not yet implemented; use compileall
# for a syntax-level check of all implemented chapters instead
python -m compileall -q s01_event_log s02_persistent_workspace s03_host_bridge \
  s04_subagents s05_agent_messages s06_compaction s07_daemon_recovery \
  s08_scheduler s09_goals s10_autonomous s11_continual_harness
```

No external API keys or third-party packages are required.

## Teaching invariants

- Each module README begins with `[返回根目录](../README.md)` and contains:
  The Problem → The Solution → How It Works → Code Walkthrough →
  Key Design Decisions → Going Deeper.
- Each `code.py` carries a `# --- PA X.Y: ... ---` tag matching `versions.md`.
- Every module has deterministic assertions and prints `[PASS]`.
- Persistence tests use temporary directories and leave no repository artifacts.
- Durable state is written before observable notification.
- Child admission handles never contain results.
- Detaching a client never implies stopping its worker.
- Compaction, limits, and passed partial gates are not completion signals.
- The immutable base prompt is never edited by refinement; only supplemental
  harness state may change, with evidence and rollback snapshots.

## Trust boundary

The real Prime Agent kernel and worker are lifecycle boundaries, not security
sandboxes. This tutorial uses a deliberately restricted AST evaluator for safe,
deterministic demonstrations; do not describe it as equivalent to production
IPython or as a general Python sandbox.

## Git

This directory is an independent Git repository. Commit here, never as a parent
repository gitlink. Preserve unrelated changes in the parent workspace.
