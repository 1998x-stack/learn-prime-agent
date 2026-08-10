# Prime Agent 教学版本树

这些版本号是教学分层，不是 Prime Agent 官方版本号。来源基线为上游提交
`a18809e00ea30638584d87b3afea7285a9d7296c`（2026-08-07）。

```text
PA 0.x — Programmatic Agent Core
├── PA 0.1  append-only session event log                 s01
├── PA 0.2  persistent program workspace                 s02
└── PA 0.3  typed host-request bridge                     s03

PA 1.x — Recursive Agents
├── PA 1.0  asynchronous child admission + registry       s04
└── PA 1.1  direct messages + retained children           s05

PA 2.x — Context and Process Continuity
├── PA 2.0  compaction + continuity capsule               s06
└── PA 2.1  daemon lease + detach / recover                s07

PA 3.x — Long-Running Policy
├── PA 3.0  heartbeat + durable scheduler                  s08
├── PA 3.1  persistent goals                               s09
└── PA 3.2  bounded autonomous continuation + gates       s10

PA 4.x — Continual Harness
└── PA 4.0  supplemental state + refinement + rollback    s11

PA 5.x — Self-Improving Long Runner
└── PA 5.0  evidence → refine → retry → verified complete s12
```

## 跨版本不变量

1. `admitted != completed`：子代理准入成功不代表任务完成。
2. `client != worker`：终端 detach 不拥有也不终止执行。
3. `limit != success`：耗尽预算不能把 goal 标成 complete。
4. `gate(scope) != whole-task-proof`：门禁只证明其覆盖范围。
5. `base prompt = immutable`：自改进只进入 supplemental harness。
6. `refinement = evidence + small diff + snapshot`：可解释、可审计、可回滚。
7. `persist → publish`：状态落盘后才对外发布事件。
