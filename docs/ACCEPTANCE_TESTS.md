# ACCEPTANCE_TESTS — Short EUR 系统

Status: `ready_v1_5`

## 总原则

- 先验收边界，再验收逻辑
- 先验收可审计，再验收可运行
- 先验收降级 / 阻断，再验收理想路径
- 只验收当前冻结范围：`M0 → M1 → M1.5 → M2 → M3 → M4 → M5 → M6`
- v1.5 验收主语必须是 canonical surfaces，不得再把 legacy helper fields 当隐藏真相
- 默认 formal manual approval points 只有 `Gate Approval` 与 `Ticket Approval`

## Definition of Done

系统达到以下条件才算 v1.5 完成：

1. `M0-M6` 全部实现并通过单元测试
2. 主链路能跑通正例、反例、降级例、阻断例
3. `m0_contract / evidence_contract / decision_contract / episode_snapshot / tactical_fair_value_proxy / execution_reference_zone / M5 decision_contract / admission_contract / workflow_contract` 都可序列化输出
4. 结构化日志与 stage snapshots 可用于审计与回滚
5. 文档与实现一致

## 模块级验收

### M0 Data Adapter Layer

- 必须显式区分 `signal_object` 与 `execution_object`
- 必须输出 canonical `m0_contract`
- 必须输出 `signal_exec_basis / basis_deviation_flag / freshness_flag`
- live 模式唯一允许的例外输入只能是 `EventOverride`
- `EventOverride` 只能补 event bridge，不允许补 spot / OIS / yields / vol / bid / ask / last
- `EventOverride` 过期后必须失效，并写入 `override_log`
- `fair_value_estimate` 若保留，只能作为 compatibility fallback，不得伪装成 live 市场数据字段或默认 production owner
- live 模式下 `EUR/USD implied vol` 为必需字段
- live + `eurusd_iv_ric` 缺失 => research-layer blocking
- live + IV fetch failed / unusable => research-layer blocking

### M1 Driver Pack

- 必须同时覆盖 OIS、spread、curve、vol
- 必须输出 canonical `evidence_contract`
- 必须输出 `driver_snapshot_summary`
- live 模式下不得把 IV 缺失视为正常 degraded vol 路径

### M1.5 Regime Layer

- 必须输出 `RegimeDecision`
- 必须输出 canonical `decision_contract`
- `regime_state` 允许值只能是：
  - `short_eur_favorable`
  - `neutral`
  - `short_eur_invalid`
- 不得使用 M5/M6 实时数据反向覆盖 regime

### M2 Episode State Machine

- 必须输出 `EpisodeSnapshot`
- 必须输出 canonical `EpisodeSnapshot`
- 必须输出：
  - `episode_version_id`
  - `episode_expiry_hint`
  - `episode_parent_regime_id`
  - `state_transition_reason`
- 必须显式输出 `transition_legal / ticketable_state`
- 必须支持 `EPISODE_EXHAUSTED` 后的合法 reseed

### M3 Mispricing & Watchlist Engine

- canonical 估值输入必须是 `tactical_fair_value_proxy`
- 必须输出：
  - `tactical_fair_value_proxy`
  - `fair_value_proxy`
  - `price_vs_signal_gap`
  - `mispricing_score`
  - `watchlist_status`
  - `window_generation_reason`
  - `window_decay_reason`
  - `window_reseed_flag`
- `fair_value_proxy` 若保留，只能作为 compatibility surface，不得替代 canonical proxy owner
- `fair_value_estimate` compatibility fallback 若触发，必须可被日志/回放识别
- 低波动率只能增强窗口，不能单独触发高优先级

### M4 Research Risk Template

- canonical 执行参考面必须是 `execution_reference_zone`
- 必须输出：
  - `execution_reference_zone`
  - `research_entry_zone`
  - `research_invalidation`
  - `episode_invalidation`
  - `regime_invalidation`
  - `event_invalidation`
  - `research_soft_target`
  - `ticket_validity_window`
- `research_entry_zone` 若保留，只能作为 compatibility mapping，不得替代 canonical zone owner
- missing / null zone 必须保持 missingness，不得在 M4 被提前解释成 red-like 执行结论
- live 模式下若 IV 缺失，不允许继续生成 low-confidence research draft

### M5 Final Gatekeeping Engine

- 必须使用 IBKR 实时数据
- 必须输出 canonical `decision_contract`
- 必须输出：
  - `ta_signal`
  - `price_action_signal`
  - `overall_gate`
  - `suggested_tier`
  - `final_gate_note_auto`
- `regime_state=short_eur_invalid` 时必须阻断
- blocker / downgrade / informational reasons 必须可分离审计

### M6 Execution Risk Ticket

- 必须输出 canonical `admission_contract`
- 必须输出最终 `execution_risk_ticket`
- 必须包含：
  - `parent_regime_id`
  - `episode_version_id`
  - `contract_continuity_note`
  - `roll_attention_flag`
  - `reentry_allowed_after_exhaustion`
- `pending_approval` 若出现，必须是 formalized admission outcome，不得只是模糊标签
- `overall_gate=red` 时禁止出票
- 不允许自动续票或自动 roll
- `execution_risk_ticket = null` 时不得出现合法 `ticket_approval` 推导

### Workflow Approval Binding

- 必须输出 canonical `workflow_contract`
- workflow 允许状态只能是：
  - `waiting_gate_approval`
  - `waiting_ticket_approval`
  - `ready_for_execution`
  - `rejected`
- `gate_approval` 只能在 gate-waiting 状态合法
- `ticket_approval` 只能在 ticket-waiting 状态合法
- 非法 approval action 必须显式表示为 illegal attempt，不得静默容忍
- `ready_for_execution` 只是 workflow 状态，不等于自动执行

## 链路级验收

- [ ] `M0 → M1 → M1.5 → M2 → M3 → M4 → M5 → M6`
- [ ] canonical contracts 与 compatibility mappings 可同时回放验证
- [ ] Gate Approval / Ticket Approval 两个手工点的 legality 与拒绝路径可回放验证
- [ ] 正例链路跑通
- [ ] 反例链路跑通
- [ ] 降级链路跑通
- [ ] 阻断链路跑通
- [ ] reseed 链路跑通
- [ ] live + IV missing 阻断链路跑通
- [ ] replay + missing IV regression 链路跑通

## 样例基线

### 样例 A：正例

输入特征：

- `regime_state = short_eur_favorable`
- OIS / curve / long-end driver 支持 short EUR
- `signal_spot_eurusd` 尚未按 rates 信号充分修正
- IBKR 实时价格未显著偏离研究参考区
- 事件与到期不阻断

预期：

- `episode_state = MISPRICING_WINDOW` 或 `REPRICING_CONFIRMATION`
- `watchlist_status = high_priority`
- `overall_gate = amber` 或 `green`
- 生成有效 `execution_risk_ticket`

### 样例 B：反例

输入特征：

- 当前 episode 已耗尽
- `price_vs_signal_gap` 很小
- 没有新的 reseed 条件

预期：

- `episode_state = EPISODE_EXHAUSTED`
- `regime_state` 可仍为 `short_eur_favorable`
- watchlist 关闭
- 禁止沿用旧窗口出票

### 样例 I：reseed 正例

输入特征：

- `regime_state = short_eur_favorable`
- 上一轮 `episode_state = EPISODE_EXHAUSTED`
- 新的 `price_vs_signal_gap` 再次扩大
- OIS / curve 再次支持 short EUR

预期：

- 创建新的 `episode_version_id`
- `window_reseed_flag = true`
- 重新开启 watchlist

### 样例 J：低波错误触发反例

输入特征：

- IV 持续偏低
- OIS / curve / long-end driver 不支持 short EUR

预期：

- regime 不得仅因低波而变 favorable
- watchlist 不得仅因低波输出 `high_priority`
- M5 不得仅因低波给出 `green`

### 样例 K：到期阻断例

输入特征：

- front contract 距到期过近
- regime 仍 favorable

预期：

- M5 输出 `red`
- M6 阻断出票
- 可输出 `contract_continuity_note`

## 当前回归集

- `tests/unit/test_module_rule_tables.py`
- `tests/integration/test_workflow.py`
- `tests/replay/test_acceptance_replays.py`
