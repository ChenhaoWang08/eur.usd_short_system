# PR-6B Valuation Consumer Cutover Regression Readout

## 回归执行

执行时间：2026-03-18

1. 重点单测：
- `pytest -q tests/unit/test_rates_relative_fair_value_engine.py tests/unit/test_regime_decision_contract.py tests/unit/test_episode_state_contract.py tests/unit/test_m4_execution_reference_zone.py tests/unit/test_v1_5_observability.py tests/unit/test_m0_contract.py`
- 结果：`41 passed`

2. replay：
- `pytest -q tests/replay/test_acceptance_replays.py`
- 结果：`6 passed`

3. 全量：
- `pytest -q`
- 结果：`129 passed`

## 必验项对照

1. `M1.5 / M2 / M4` 不再把 `valuation_context` 当 canonical input：
- 通过（源码无 direct read，新增测试覆盖）

2. canonical valuation outputs 仍正常：
- 通过（Stage 2 与全链路回放通过）

3. `manual_input / legacy_research_snapshot` 不再通过 sidecar 进入 M1.5/M2/M4 主链：
- 通过（derived-only gate + fallback proxy 阻断 + 新增定向测试）

4. Stage 2 fair value / band / mispricing 主链仍通过：
- 通过（`test_rates_relative_fair_value_engine.py` 全通过）

5. Stage 3 risk template / gate / ticketability 未中断：
- 通过（acceptance replay + 全量测试通过）

6. rollback 可用：
- 可用（本 PR 变更集中于 consumer wiring 与 contract 标记，可按文件级回滚）

## 残余风险

- `RatesRelativeFairValueEngine` 仍存在 `valuation_context` fallback（兼容债务）
- 当前已通过 downstream derived-only gate 阻断其进入 M1.5/M2/M4 canonical decision path
