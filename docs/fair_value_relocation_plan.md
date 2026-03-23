# Fair Value Relocation Plan

## 目标

完成 Task 7 `Fair Value Relocation Prep`。

本任务不实现新的 fair value 算法，只把 `fair_value_estimate` 从 M0 boundary 语义上迁出，并为 Stage 2 独立 valuation mainline 做准备。

## 当前注入点

当前 manual fair value 注入点在：

- [lseg_workspace.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/lseg_workspace.py)

当前行为：

- `manual_fair_value_estimate` 从 config 读取
- 注入 `LSEGResearchSnapshot.fair_value_estimate`
- live path 中还会在 `fetch_log.manual_inputs.fair_value_estimate` 留痕

## 为什么不应属于 M0

`fair_value_estimate` 不是 raw market observable，而是 valuation judgment / compatibility scalar。

它不应该和以下纯 market facts 混在一起：

- `eurusd_spot`
- OIS changes
- 2Y / 10Y yields
- implied / realized vol

如果继续放在 M0 `research_snapshot`：

- 会让 M0 看起来在 own valuation
- 会让下游继续把 manual scalar 当 default production truth
- 会让 Stage 2 难以建立独立 valuation engine

## Stage 1 临时迁出方案

Stage 1 已引入 `valuation_context` sidecar：

- `fair_value_estimate`
- `availability_status`
- `source_reference`
- `source_type`
- `compatibility_only`
- `provenance`

当前 source types：

- `manual_input`
- `legacy_research_snapshot`
- `missing`

当前姿态明确为：

- `compatibility_only = true`

## 当前下游接入方式

Stage 1 已把以下模块的 fair value 读取改到 `valuation_context`：

- M1.5
- M2
- M3
- M4

这一步的目的不是升级模型，而是把依赖点从 M0 boundary 中抽离出来。

## Manual Input 暂存方案

Stage 1 保留 manual fair value，但只能通过：

- `valuation_context.source_type = manual_input`

来显式暴露。

也就是说：

- manual input 暂时还在
- 但它已经不再属于 M0 market snapshot

## Phase 2 接口建议

Stage 2 应引入独立估值对象，例如：

- `RatesRelativeFairValueEngine`
- `RatesRelativeFairValueOutput`

最小接口建议：

- `fair_value_estimate`
- `fair_value_band_low`
- `fair_value_band_high`
- `mispricing_gap`
- `mispricing_zscore`
- `mispricing_state`
- `feature_snapshot`
- `coefficient_snapshot`
- `model_version`
- `fallback_applied`
- `fallback_reason`

Stage 2 上线后，`valuation_context` 的临时姿态应变成：

- canonical valuation output 的 transport / compatibility bridge
- 不再直接承载 manual scalar 为主路径

## Before / After

### Before

Frozen baseline [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json) 中：

- `research_snapshot.fair_value_estimate = 0.95`

### After

After-state sample [post_stage1_event_context_missing.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_event_context_missing.json) 中：

- `research_market_snapshot` 不再有 `fair_value_estimate`
- `valuation_context.fair_value_estimate = 0.95`
- `valuation_context.source_type = manual_input`

## 验证命令

```bash
pytest -q tests/unit/test_m0_contract.py tests/unit/test_m3_tactical_fair_value_proxy.py tests/unit/test_m4_execution_reference_zone.py
pytest -q
```

## 测试结果

- focused valuation boundary tests
  - pass
- full suite
  - `111 passed`

## 风险

- raw adapter schema 仍保留 `LSEGResearchSnapshot.fair_value_estimate`，因为 Stage 1 没有重写 adapter-level raw object。
- `valuation_context` 当前仍是 compatibility-only transport，不是 Stage 2 valuation engine。
- M5 目前还不直接消费独立 valuation output；这是 Stage 2 / Stage 3 任务，不在 Stage 1 范围。

## Rollback

推荐回滚方式：

- revert Stage 1 fair-value relocation-prep commit

本地回滚文件：

- [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py)
- [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py)
- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)

rollback verification:

- valuation sidecar 只影响 fair value 读取路径
- 不会独立改动 workflow / gate 参数

