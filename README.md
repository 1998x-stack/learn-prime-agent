# Learn Prime Agent — 长运行、自改进 Agent From Scratch

> **English TL;DR:** Rebuild Prime Agent's two most valuable mechanisms from scratch using only the Python standard library (no model API, no API key): (1) **long-running** — sessions, workspace state and goals survive a terminal/context window; (2) **self-improving** — extract evidence from failed trajectories and make small, rollbackable improvements to the supplemental harness. 13 modules (s00–s12, PA 0.1→5.0), each a self-contained mechanism with a `[PASS]` gate. Faithful to upstream PrimeIntellect/prime-agent + the Continual Harness paper.

从零用 Python 标准库实现 Prime Agent 最值得学习的两条主线：：

- **Long-running**：会话、工作状态和目标不依赖一个终端或一个上下文窗口；
- **Self-improving**：从失败轨迹提取证据，对 supplemental harness 做小步、可回滚改进。

本教程参考 [PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)
提交 `a18809e`、官方 RLM/architecture/long-running 文档，以及论文
[Continual Harness](https://arxiv.org/abs/2605.09998)。它不是上游 TypeScript
代码的翻译，而是一套无需模型 API、可以逐章运行的机制重建。

## 全局架构

```text
client ─attach/detach─> worker ─owns─> session queue + workspace + children
                              │
                              ├─ append-only transcript / snapshots
                              ├─ heartbeat / schedules / persistent goal
                              ├─ compaction / autonomous continuation / gates
                              └─ continual harness: evidence → small diff → rollback
```

| 模块 | 教学版本 | 核心机制 | 关键问题 |
|---|---|---|---|
| [s00_overview](s00_overview/) | — | 全景与信任边界 | Prime Agent 为什么不是普通 while-loop？ |
| [s01_event_log](s01_event_log/) | PA 0.1 | JSONL event log | 崩溃后怎样知道发生过什么？ |
| [s02_persistent_workspace](s02_persistent_workspace/) | PA 0.2 | program workspace | 怎样让工作状态跨轮存在？ |
| [s03_host_bridge](s03_host_bridge/) | PA 0.3 | typed host bridge | Python 如何请求 host 权威操作？ |
| [s04_subagents](s04_subagents/) | PA 1.0 | async subagents | 如何准入子任务但不伪造完成？ |
| [s05_agent_messages](s05_agent_messages/) | PA 1.1 | direct messaging | busy/idle agent 如何可靠收消息？ |
| [s06_compaction](s06_compaction/) | PA 2.0 | compaction | 怎样压缩上下文又保留连续性？ |
| [s07_daemon_recovery](s07_daemon_recovery/) | PA 2.1 | detach/recover | 为什么 client 退出不应停止工作？ |
| [s08_scheduler](s08_scheduler/) | PA 3.0 | heartbeat/schedule | 定时提示怎样避免重复与积压？ |
| [s09_goals](s09_goals/) | PA 3.1 | persistent goal | 怎样让目标跨轮继续且诚实完成？ |
| [s10_autonomous](s10_autonomous/) | PA 3.2 | bounded autonomy | 如何继续推进但不越过预算和证据？ |
| [s11_continual_harness](s11_continual_harness/) | PA 4.0 | refinement ledger | Agent 可以改什么，怎样回滚？ |
| [s12_self_improving](s12_self_improving/) | PA 5.0 | comprehensive loop | 如何把失败变成下一次可验证改进？ |

## Quickstart

```bash
python s01_event_log/code.py
python s12_self_improving/code.py
# 语法级验证全部章节（scripts/verify_all.py 尚未实现，暂以 compileall 替代）
python -m compileall -q s01_event_log s02_persistent_workspace s03_host_bridge \
  s04_subagents s05_agent_messages s06_compaction s07_daemon_recovery \
  s08_scheduler s09_goals s10_autonomous s11_continual_harness
```

只需要 Python 3.11+ 标准库，不调用真实模型、不需要 API key。

## 学习方式

每章只增加一个主机制，`code.py` 完全自包含。先读 README 的问题和状态机，再运行
代码观察 `[PASS]`。最后用 `versions.md` 对照版本不变量，尤其注意：准入、压缩、
预算耗尽和局部门禁都不等于任务完成。

## 信任模型与非目标

真实 Prime Agent 的 worker/kernel 提供生命周期和故障隔离，不是安全沙箱。教程
s02 的 AST 白名单只是为了安全演示持久计算状态，也不是通用 sandbox。教程不实现
真实 provider、TUI、Jupyter transport 或 OS daemon；这些生产边界会在每章
Going Deeper 中映射回上游。

## Sources

- [Prime Agent README](https://github.com/PrimeIntellect-ai/prime-agent)
- [Architecture overview](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/packages/coding-agent/docs/architecture.md)
- [Long-running agents](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/packages/coding-agent/docs/long-running-agents.md)
- [RLM programming model](https://github.com/PrimeIntellect-ai/prime-agent/blob/main/packages/coding-agent/docs/rlm.md)
- [Continual Harness paper](https://arxiv.org/abs/2605.09998)
