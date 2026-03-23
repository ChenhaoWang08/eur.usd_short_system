# Stage 1 Regression Readout

## 目标

完成 Task 9 `Stage 1 Regression`，验证以下 6 点：

1. baseline 可回放
2. M0 输出中无 event
3. M0 不再承载 fair value
4. `days_to_expiry = 0` 不再默认 eligible
5. quote fallback 可结构化识别
6. compatibility posture 变更未破坏最小可运行性

## 验证命令

### Focused contract / workflow / observability regression

```bash
pytest -q tests/unit/test_m0_contract.py tests/unit/test_m1_driver_contract.py tests/unit/test_regime_decision_contract.py tests/unit/test_episode_state_contract.py tests/unit/test_m3_tactical_fair_value_proxy.py tests/unit/test_m4_execution_reference_zone.py tests/unit/test_m5_blocker_downgrade_contract.py tests/unit/test_m6_admission_contract.py tests/unit/test_workflow_binding_contract.py tests/unit/test_v1_5_observability.py
```

结果：

- `57 passed`

### Replay / integration / compatibility regression

```bash
pytest -q tests/replay/test_acceptance_replays.py tests/integration/test_workflow.py tests/unit/test_module_rule_tables.py tests/unit/test_interface_contracts.py tests/unit/test_structured_logging.py tests/unit/test_feishu_notifier.py
```

结果：

- `32 passed`

### Full regression

```bash
pytest -q
```

结果：

- `111 passed`

## Before / After 证据

### 1. baseline 可回放

Before:

- frozen baseline:
  - [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json)

After:

- Stage 1 replay artifact:
  - [post_stage1_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_replay_output.json)

结论：

- baseline retained
- current code path still replayable / serializable

### 2. M0 输出中无 event

Before:

- baseline `research_snapshot.event_name = Live market snapshot`
- baseline `research_snapshot.hours_to_event = 999`

After:

- `post_stage1_replay_output.json`
  - `market_context.research_market_snapshot` 无 event fields
- `post_stage1_event_context_missing.json`
  - `event_context.availability_status = missing`

### 3. M0 不再承载 fair value

Before:

- baseline `research_snapshot.fair_value_estimate = 0.95`

After:

- `research_market_snapshot` 无 `fair_value_estimate`
- `valuation_context.fair_value_estimate` 保留 compatibility bridge

### 4. `days_to_expiry = 0` 不再默认 eligible

Before:

- baseline `days_to_expiry = 0`
- baseline `m0_contract.admission_status = eligible`

After:

- [post_stage1_same_day_expiry_error.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_same_day_expiry_error.json)
  - `execution_contract_status = expired_or_same_day_expiry`
  - `m0_contract.admission_status = blocked`

### 5. quote fallback 可结构化识别

Before:

- baseline quote fallback 主要靠 notes / missing_fields

After:

- [post_stage1_quote_fallback_context.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_quote_fallback_context.json)
  - `quote_reference_type = historical_bar_close`
  - `quote_quality_status = fallback_bar_close`
  - `fallback_applied = true`
  - `fallback_reason = bid_ask_last_missing`

### 6. compatibility posture 未破坏最小可运行性

证据：

- replay acceptance tests pass
- integration workflow tests pass
- full suite pass

## 已知风险

- Stage 1 只做 boundary cleanup，没有引入新的 valuation mainline；`valuation_context` 当前仍是 compatibility bridge。
- raw adapter objects 仍保留 old fields；Stage 1 修的是 M0 boundary，不是 raw input schema 全面重写。
- 当前工作区已经带有 earlier v1.5 phase modifications；正式 rollback 应以独立 commit / PR 为单位，而不是盲目整文件 restore。

## Rollback 方法

推荐方式：

- 每个 Stage 1 task 独立 commit / PR
- 用 `git revert <commit>` 做任务级回退

如果只在当前工作区本地回退，至少要按任务范围恢复：

- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py)
- [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- [m1_event_driver.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_event_driver.py)
- [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py)
- [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py)
- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)
- [test_m0_contract.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_m0_contract.py)
- [test_m3_tactical_fair_value_proxy.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_m3_tactical_fair_value_proxy.py)

## Rollback 验证结果

- rollback surface 已经明确到 M0 + direct consumers + focused tests
- Stage 1 没有改 gate thresholds / workflow semantics / M3-M6 ownership
- 因此任务级回退理论上是可切分的，但正式执行应基于独立 commit，而不是当前脏工作区直接整包 restore

## 结论

Stage 1 regression 结果：

- baseline replayable
- M0 market boundary 已清理
- event 已迁出 M0 canonical snapshot
- fair value 已迁出 M0 canonical snapshot
- same-day expiry 不再默认 eligible
- quote fallback 已结构化透明
- full regression green

