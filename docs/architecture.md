# Architecture Notes

## 首版目标

这个版本先解决三件事：

1. 把 Short EUR 的 PFTM 工作流拆成明确的 `M0-M6`
2. 把两个审批点写进主流程，而不是事后补丁
3. 让每个阶段都留下可审计、可回滚的快照

## 模块职责

### M0 Data Adapter Layer

- 接收 `LSEGResearchSnapshot` 与 `IBKRExecutionSnapshot`
- 统一时间语义、延迟检查与字段标准化
- 显式产出：
  - `signal_object`
  - `execution_object`
  - `signal_exec_basis`
  - `basis_deviation_flag`

### M1 Event Driver Pack

- 聚焦事件驱动 short EUR 的触发来源
- 当前首版使用以下代理变量：
  - ECB/Fed OIS 前端重定价差
  - EU/US 2Y 与 10Y 利差确认
  - event window 是否激活
  - realized/implied vol 是否支持主题延续

### M2 Thesis State Machine

- 根据 `M1` 输出把 thesis 维护为：
  - `neutral`
  - `monitoring`
  - `active_short`
  - `conviction_short`
  - `invalidated`

### M3 Mispricing & Watchlist Engine

- 衡量 `EUR/USD spot` 相对 fair value 的错价
- 只做单策略 watchlist，不做全市场 ranking
- basis 偏离时不会直接视为可执行 `armed`

### M4 Research Risk Template

- 从研究层生成 spot 语义下的 entry / stop / target 框架
- 用 realized vol 推出 stop / target 的第一版模板
- 明确保留 thesis invalidation 条件

### M5 Final Gatekeeping Engine

- 使用 IBKR 实时价格判断：
  - timing
  - price action
  - spread quality
  - expiry hygiene
  - basis 偏离是否需要降级
- 输出：
  - `red / amber / green`
  - `suggested_tier`

### M6 Execution Risk Ticket

- 将 spot 语义的研究风险模板映射成 futures 票据
- 明确保留 `manual_only`
- 不包含自动下单行为

## 审批流

### Gate Approval

- `approve`
- `downgrade`
- `reject`

### Ticket Approval

- `approve`
- `reject`

## 回滚机制

- `WorkflowResult.stage_snapshots` 保存每一阶段的序列化快照
- `WorkflowResult.rollback_to(stage_name)` 返回对应阶段快照副本
- 首版回滚是“恢复到该阶段的已知输出”，不负责反向修改外部系统

## 后续扩展方向

- 接入真实 LSEG Workspace adapter
- 接入真实 IBKR contract resolver / realtime bars
- 增加持久化 journal
- 加入 event calendar 与 regime backfill
- 增加更细的 tier sizing policy
