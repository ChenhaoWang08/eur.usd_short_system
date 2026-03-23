# PR-6B Valuation Consumer Cut Readout

## 本次实际改动文件

- `short_eur_system/m1_5_regime_layer.py`
- `short_eur_system/m2_thesis_state_machine.py`
- `short_eur_system/m4_research_risk_template.py`
- `short_eur_system/engine.py`
- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/domain.py`

测试更新：
- `tests/unit/test_rates_relative_fair_value_engine.py`
- `tests/unit/test_regime_decision_contract.py`
- `tests/unit/test_episode_state_contract.py`
- `tests/unit/test_m4_execution_reference_zone.py`
- `tests/unit/test_v1_5_observability.py`
- `tests/replay/test_acceptance_replays.py`
- 以及签名联动测试文件：
  - `tests/unit/test_module_rule_tables.py`
  - `tests/unit/test_m5_blocker_downgrade_contract.py`
  - `tests/unit/test_m3_tactical_fair_value_proxy.py`
  - `tests/unit/test_m6_admission_contract.py`
  - `tests/unit/test_stage3_decision_ticketability.py`
  - `tests/unit/test_m0_contract.py`

## Consumer Cut 明细

### M1.5 (`m1_5_regime_layer.py`)
- `run(...)` 新增入参 `valuation_output`
- 移除对 `context.valuation_context` 的读取
- `fair_value_estimate` 仅在 `valuation_output.availability_status == "derived"` 时采用
- 非 derived 时使用 spot-neutral fallback（不读取 sidecar）
- `decision_contract` 增加估值输入 trace/provenance：
  - `valuation_input_mode`
  - `valuation_availability_status`
  - `valuation_fallback_applied`
  - `valuation_source_reference`
  - `valuation_canonical_input`

### M2 (`m2_thesis_state_machine.py`)
- `run(...)` 新增入参 `valuation_output`
- 移除对 `context.valuation_context` 的读取
- `price_gap` 使用 canonical valuation 输入（derived-only）
- 非 derived 时回退到 spot-neutral（不读 sidecar）

### M4 (`m4_research_risk_template.py`)
- 删除 `_valuation_reference()` 中 `context.valuation_context` fallback
- `valuation_output` 仅 derived 才作为 valuation reference
- tactical proxy 仅在 `fallback_triggered == False` 时可作为补充引用
- 非 derived 且 proxy fallback 时走 `spot - sigma * multiplier` 的非 sidecar 路径
- `template_missing_fields` 对 `valuation_output_missing` 改为 derived-aware 判断

### Engine Wiring (`engine.py`)
- 显式把 `valuation_output` 传给：
  - `RegimeLayerEngine.run(...)`
  - `EpisodeStateMachine.run(...)`
- Stage 2 structured log 更新为 sidecar-only 兼容口径

## RatesRelativeFairValueEngine 检查
- 未改主公式
- 仍保留 `valuation_context` 作为 internal compatibility fallback
- 未新增新的 direct consumer
