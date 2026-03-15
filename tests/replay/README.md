# Replay Tests

放置正例 / 反例 / 降级 / 阻断回放样例测试。

当前已落地的最小 acceptance guardrail 回放：

- 正例：典型错价窗口成立
- 降级：basis 偏离阻断绿色 gate
- 反例：到期过近触发 red gate，禁止出票
- 阻断：`gate_approval=reject` 直接停止链路
