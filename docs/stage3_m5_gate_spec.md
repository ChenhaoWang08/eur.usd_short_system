# Stage 3 M5 Gate Spec

## Goal

让 M5 明确消费 setup qualification 和 risk template，而不是只依赖散落的 legacy helper fields。

## Current Inputs

- valuation significance
- regime / valuation alignment
- setup state / setup tier
- template quality
- execution readiness
- fallback status

## Current Outputs

- `final_gate`
- `final_tier`
- `blocker_reasons`
- `downgrade_reasons`
- `approval_recommendation`
- `gate_confidence`
- `gate_summary`

## Current Rule

- hard blockers 仍优先覆盖
- setup / template 问题进入 blocker 或 downgrade taxonomy
- gate summary 必须能区分：
  - 交易不该做
  - setup 已有但仍需降级
  - 模板未完整
