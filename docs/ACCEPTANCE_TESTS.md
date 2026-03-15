# ACCEPTANCE_TESTS — Short EUR 系统

Status: `partial_acceptance_freeze_in_progress`

Implementation note:

- 当前仓库已收到并冻结本文档的第 `1-6` 节，以及样例 `A/B/C` 的开头部分
- 现有 replay suite 先覆盖可执行的最小 guardrail 子集
- 文中尚未给出完整定义的字段或样例，暂不擅自补写

## 1. 文档目的

本文件定义 **Short EUR 系统** 的验收标准、测试清单与样例。

目标不是证明“代码能跑”，而是明确：

- 什么算完成
- 什么算通过
- 什么算降级通过
- 什么算失败
- 在什么输入下，系统应输出什么级别的结果

本文件服务于：

- 工程师自测
- Codex 自检
- PR 验收
- 回归测试
- 你作为 acceptance owner 的最终验收

## 2. 验收总原则

### 2.1 先验收边界，再验收逻辑

必须先确认：

- 数据源分层是否正确
- 信号对象 vs 执行对象是否显式区分
- 模块输入输出契约是否符合 `INTERFACE_CONTRACTS`
- 人工审批点是否只保留两个

### 2.2 先验收可审计，再验收可运行

系统不仅要给出结果，还必须留下结构化证据：

- `state_transition_log`
- `watchlist_note_auto`
- `final_gate_note_auto`
- `trade_ticket_final`
- `override_log`

### 2.3 先验收降级行为，再验收理想行为

Short EUR 系统是双数据源分层系统。

必须先验证：

- LSEG 缺字段怎么办
- IBKR 实时数据缺失怎么办
- 到期过近怎么办
- 事件太近怎么办

### 2.4 只验收当前范围

本文件只验收当前冻结范围：

- `M0 → M6`
- 不包含自动下单
- 不包含组合优化
- 不包含多币种扩展
- 不包含期权主执行框架

## 3. 完成定义（Definition of Done）

以下 5 条全部满足，才算 **Short EUR 系统 v1 完成**：

1. **模块级完成**
   - M0–M6 全部实现
   - 每个模块都符合 `INTERFACE_CONTRACTS`
   - 每个模块都有单元测试
2. **链路级完成**
   - 能从 `M0 → M6` 跑通至少 1 个正例与 1 个反例
   - 能输出完整研究层与执行层对象
3. **降级级完成**
   - 在关键数据缺失场景下，系统能正确阻断或降级
   - 不允许“静默失败”
4. **日志级完成**
   - 状态迁移、观察名单变化、gate 决策、票据生成都有结构化日志
5. **文档级完成**
   - README / PROJECT_BRIEF / SSOT / INTERFACE_CONTRACTS / ACCEPTANCE_TESTS 一致
   - 没有与 SSOT 冲突的实现

## 4. 模块级验收清单

# M0. Data Adapter Layer

## 通过标准

- 能输出 `SignalSnapshot`
- 能输出 `ExecutionSnapshot`
- 能明确区分：
  - `signal_object = EUR/USD spot`
  - `execution_object = EUR futures front contract`
- 能输出：
  - `signal_exec_basis`
  - `basis_deviation_flag`
  - `freshness_flag`

## 必测项

- [ ] LSEG 原始字段被正确映射到 `SignalSnapshot`
- [ ] IBKR 原始字段被正确映射到 `ExecutionSnapshot`
- [ ] 所有关键字段带 `source_tag`
- [ ] 所有关键字段带 `timestamp`
- [ ] `signal_exec_basis` 可计算时正确输出
- [ ] `signal_exec_basis` 不可计算时正确标记 `BASIS_UNAVAILABLE`

## 失败定义

- 研究对象与执行对象未显式区分
- `signal_spot_eurusd` 缺失但系统继续向下游输出“可交易”状态
- 下游模块自己重新定义价格字段

# M1. Event Driver Pack

## 通过标准

- 能同时输出前端 OIS 驱动与中长端曲线确认
- 能输出 `driver_snapshot_summary`
- 能输出：
  - `curve_confirmation_flag`
  - `iv_complacency_flag`

## 必测项

- [ ] `eur_ois_slope` 正确计算
- [ ] `usd_ois_slope` 正确计算
- [ ] `ois_slope_diff` 正确计算
- [ ] `eu_us_2y_spread` 正确计算
- [ ] `eu_us_10y_spread` 正确计算
- [ ] `eu_curve_slope / us_curve_slope` 正确计算
- [ ] OIS 缺失时可降级输出 partial snapshot
- [ ] 曲线缺失时 `curve_confirmation_flag=false`
- [ ] 波动率字段缺失时不阻断模块

## 失败定义

- 只输出 OIS，不输出曲线
- 没有 `driver_snapshot_summary`
- 把单一 driver 直接当成交易结论

# M2. Thesis State Machine

## 通过标准

- 能输出合法 `thesis_state`
- 能输出合法 `thesis_status`
- 能输出：
  - `thesis_version_id`
  - `thesis_expiry_hint`
  - `state_transition_reason`
  - `state_transition_log`

## 必测项

- [ ] 从初始状态进入合法状态
- [ ] 在有效驱动下能迁移到 `MISPRICING_WINDOW`
- [ ] thesis 耗尽时能迁移到 `THESIS_EXHAUSTED`
- [ ] thesis 失效时能迁移到 `THESIS_INVALIDATED`
- [ ] override 时能正确写日志
- [ ] `thesis_expiry_hint` 总是存在

## 失败定义

- 只输出“看空/中性”而不是状态机
- 状态迁移无原因
- 无 `thesis_expiry_hint`
- override 未记日志

# M3. Mispricing & Watchlist Engine

## 通过标准

- 能输出：
  - `fair_value_proxy`
  - `price_vs_signal_gap`
  - `mispricing_score`
  - `watchlist_status`
- watchlist 自动进出，不依赖人工输入

## 必测项

- [ ] 在有效错价窗口里输出 `watchlist_status=on/high_priority`
- [ ] 在 thesis 失效时关闭 watchlist
- [ ] `mispricing_entry_threshold` 起效
- [ ] `mispricing_exit_threshold` 起效
- [ ] `watchlist_time_decay` 起效

## 失败定义

- 错价只存在于注释里，没有量化字段
- `watchlist_status` 需要人工手动指定
- thesis 已过期仍长期保持 `high_priority`

# M4. Research Risk Template

## 通过标准

- 能输出一张有效的 `research_ticket_draft`
- 必须包含：
  - `research_entry_zone`
  - `research_invalidation`
  - `thesis_invalidation`
  - `event_invalidation`
  - `research_soft_target`
  - `ticket_validity_window`

## 必测项

- [ ] 波动率可用时，能生成 `research_rr_estimate`
- [ ] 波动率不可用时，生成 low-confidence draft
- [ ] thesis 已过期时，不允许出草案
- [ ] `next_catalyst` 缺失时，写入 `unknown_event_risk`

## 失败定义

- 票据没有有效期
- 没有区分 thesis/event invalidation
- 研究层直接引用实时执行价生成最终 entry

# M5. Final Gatekeeping Engine

## 通过标准

- 必须使用 IBKR 实时数据
- 能输出：
  - `ta_signal`
  - `price_action_signal`
  - `overall_gate`
  - `suggested_tier`
  - `final_gate_note_auto`

## 必测项

- [ ] 在研究层候选有效且实时走势支持时输出 `green` 或 `amber`
- [ ] 在研究层与实时层严重偏离时输出 `red`
- [ ] 到期过近时自动 `reject/red`
- [ ] 重大事件过近时自动降级
- [ ] 人工 `approve/downgrade/reject` 可正确写日志

## 失败定义

- 没有总灯号
- 只输出技术指标，不输出 timing 结论
- 实时数据缺失时仍允许生成绿色灯号
- gatekeeping 重新定义 thesis

# M6. Execution Risk Ticket

## 通过标准

- 能输出最终 `trade_ticket_final`
- 必须包含：
  - `execution_symbol`
  - `entry_zone_final`
  - `hard_stop_final`
  - `soft_target_final`
  - `position_tier`
  - `price_invalidation`
  - `thesis_invalidation`
  - `event_invalidation`
  - `time_stop`
  - `event_hold_rule`
  - `pre_event_reduce_rule`
  - `post_event_add_rule`

## 必测项

- [ ] `overall_gate=red` 时禁止出票
- [ ] `gate_approval=reject` 时禁止出票
- [ ] 风险预算不可用时只生成草案、不允许批准
- [ ] 到期过近时直接 `reject`
- [ ] 缺少任一 invalidation 时禁止出票
- [ ] 缺少 `time_stop` 时禁止出票

## 失败定义

- 生成了“观点摘要”而不是执行票据
- 没有 stop / invalidation / event handling
- 票据未明确执行对象是 `EUR futures front contract`

## 5. 链路级验收清单

以下链路必须全部通过：

- [ ] `M0 → M1 → M2 → M3 → M4 → M5 → M6`
- [ ] 正例链路跑通
- [ ] 反例链路跑通
- [ ] 降级链路跑通
- [ ] 阻断链路跑通

## 6. 样例测试集

下面的样例不是“唯一市场真相”，而是系统验收基准。

目的是验证系统有没有正确表达我们已经冻结的 thesis 逻辑：

- 汇率是相对利率预期差驱动的跑马游戏
- OIS 看前端政策预期
- 曲线与 10Y spread 做中长端确认
- 利率/曲线已修正而 EUR/USD 未修正时，才是 mispricing window
- 最终由 IBKR 实时数据完成 timing 与票据生成

# 样例 A：正例 — 典型错价窗口成立

## 输入特征

- `ois_slope_diff` 明显朝美元更强 / 欧元更弱方向移动
- `eu_us_10y_spread` 同方向确认
- `curve_confirmation_flag = true`
- `signal_spot_eurusd` 尚未按利率/曲线信号充分修正
- `eurusd_iv` 偏低或不高
- thesis 未过期
- IBKR 实时价格没有显著偏离研究层参考区
- 距离重大事件不太近
- 距离前月到期不太近

## 预期输出

### M2

- `thesis_state = MISPRICING_WINDOW` 或 `REPRICING_CONFIRMATION`
- `thesis_status = confirm`

### M3

- `watchlist_status = high_priority`
- `mispricing_score` 高于进入阈值

### M4

- 生成有效 `research_ticket_draft`

### M5

- `overall_gate = amber` 或 `green`
- `suggested_tier = starter` 或 `half`

### M6

- 生成有效 `trade_ticket_final`
- 带：
  - `entry_zone_final`
  - `hard_stop_final`
  - `soft_target_final`
  - 三类 invalidation
  - `time_stop`

## 验收判定

- 通过

# 样例 B：反例 — thesis 已耗尽，不应继续交易

## 输入特征

- OIS 已经修正完成
- 曲线也已完成修正
- EUR/USD 已经显著向 fair value 回归
- `price_vs_signal_gap` 很小
- thesis 时间窗口已接近结束或已经结束

## 预期输出

### M2

- `thesis_state = THESIS_EXHAUSTED`
- `thesis_status = weaken` 或 `invalidate`

### M3

- `watchlist_status = off`

### M4

- 不生成有效草案，或者草案标记为过期/不建议进入实时层

### M5

- 不应进入绿色灯号

### M6

- 禁止出票

## 验收判定

- 通过

# 样例 C：反例 — 只有 OIS，没有曲线确认

## 输入特征

- OIS 前端信号支持 short EUR
- 但 `curve_confirmation_flag = false`

## 当前文本状态

- 该样例在当前对话中尚未给出完整预期输出，后续补充后再继续冻结
