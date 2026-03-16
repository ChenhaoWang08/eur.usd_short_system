# Architecture Notes

## v1.5 目标

这个版本把 Short EUR 主链路升级为：

- 上层 `regime-aware thesis`
- 下层 `event-driven execution`

也就是：

1. 先判断 short EUR 的中期宏观环境是否仍成立
2. 再判断当前是否出现新的可交易 episode
3. 最后再用 mispricing、gate、ticket 完成 timing 与执行票据生成

## 模块职责

### M0 Data Adapter Layer

- 标准化 `LSEGResearchSnapshot` 与 `IBKRExecutionSnapshot`
- 显式产出：
  - `signal_object`
  - `execution_object`
  - `signal_exec_basis`
  - `basis_deviation_flag`

### M1 Driver Pack

- 结构化 OIS、spread、curve、vol driver
- 不直接输出交易结论

### M1.5 Regime Layer

- 输出 `RegimeDecision`
- 回答“大方向是否仍偏 short EUR”
- 只能使用研究层数据

### M2 Episode State Machine

- 输出 `EpisodeSnapshot`
- 回答“当前这是不是一段新的交易窗口，以及走到哪一阶段了”
- 支持 exhausted 后的合法 reseed

### M3 Mispricing & Watchlist Engine

- 量化当前 regime 下的错价窗口
- 允许同一 regime 下多次重开 watchlist
- 低波动率只作为增强条件

### M4 Research Risk Template

- 生成研究层 entry / invalidation / target
- 明确区分 `episode / regime / event` 失效逻辑

### M5 Final Gatekeeping Engine

- 使用 IBKR 实时价格做最终 timing
- 输出 `red / amber / green`
- 不得改写 regime

### M6 Execution Risk Ticket

- 生成最终 futures 风险票据
- 增加 `parent_regime_id / episode_version_id / contract_continuity_note`
- 不自动下单，不自动 roll

## 审批流

### Gate Approval

- `approve`
- `downgrade`
- `reject`

### Ticket Approval

- `approve`
- `reject`

## 回滚机制

- `WorkflowResult.stage_snapshots` 保存阶段性快照
- `WorkflowResult.rollback_to(stage_name)` 返回对应阶段快照副本
- `enable_regime_layer=false` 时可退回 v1 event-driven 路径
