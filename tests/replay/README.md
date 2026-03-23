# Replay Tests

放置正例 / 反例 / 降级 / 阻断回放样例测试。

PR-6A 之后：fixture 中若仍包含 legacy `event_*` 字段，仅作 historical payload 保留，不参与当前运行决策链。

当前已落地的 v1.5 acceptance guardrail 回放：

- 正例：验证 `M0 → M6 + workflow` canonical contracts 全链路可序列化
- 待批：`gate_approval=approve` 进入 `waiting_ticket_approval`，验证 `pending_approval` 与 workflow legality
- 降级：basis 偏离阻断绿色 gate，并保持 gate-waiting workflow surface
- 反例：到期过近触发 red gate，验证 blocker + illegal workflow action 不推进出票
- 阻断：`gate_approval=reject` 直接停止链路并显式进入 rejected workflow path
- reseed：在 `EPISODE_EXHAUSTED` 后合法重开窗口，并保留 alias compatibility
