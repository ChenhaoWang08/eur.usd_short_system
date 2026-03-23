# PR-6B Valuation Output Cleanup Readout

## Contract / Summary 清理点

### 1) Stage 2 observability 文案
文件：`short_eur_system/engine.py`

- `compatibility_surfaces` 从
  - `("valuation_context", "research_snapshot.fair_value_estimate")`
  改为
  - `("valuation_context_sidecar",)`
- `fallback_state` 文案从 `legacy_fallback` 改为 `compatibility_sidecar_fallback`

作用：避免把 legacy valuation source 误表达为当前 canonical owner。

### 2) M1.5 decision contract
文件：`short_eur_system/m1_5_regime_layer.py`

新增 canonical valuation trace：
- `valuation_input_mode`
- `valuation_availability_status`
- `valuation_fallback_applied`
- `valuation_source_reference`

新增 provenance：
- `valuation_contract_version`
- `valuation_model_version`
- `valuation_canonical_input`

作用：在 replay/日志中明确“是否真正走了 canonical valuation path”。

### 3) M0 bridge posture
文件：`short_eur_system/m0_data_adapter.py`

- `valuation_context.direct_consumer_reads_allowed = false`

作用：把输出契约中的 bridge 姿态与当前 cutover 状态对齐。

## deprecated / compatibility-only 声明

当前暂留但已降级为 compatibility-only 的估值 sidecar:
- `valuation_context.*`

声明方式：
- domain 注释 + bridge posture + structured logs 统一口径
- 不新增 direct consumer

