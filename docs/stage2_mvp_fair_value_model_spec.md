# Stage 2 MVP Fair Value Model Spec

## Goal

用最小可解释模型替代 `manual fair value` 主路径。

## Model Form

```text
fair_value_t = a + b1*x1_t + b2*x2_t + b3*x3_t
```

当前实现参数来自 [config.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/config.py)：

- `a = 1.1000`
- `b1 = 0.00030`
- `b2 = 0.00012`
- `b3 = 0.00005`

模型版本：

- `rrfv.mvp.v1`

估计窗口标签：

- `governed_static_coefficients_2026-03-17`

## Coefficient Source

当前系数不是黑箱训练产物，而是受治理的 MVP 静态系数：

- 用于建立独立估值主链
- 允许完整回放
- 允许后续在 Phase/Stage 中被更严格的估计流程替换

## Factor Interpretation

- `x1` 越负，表示 ECB 相对 FED 的前端 OIS 曲线更弱，倾向压低 EUR fair value
- `x2` 越负，表示 EU vs US 2Y 利差更弱，倾向压低 EUR fair value
- `x3` 越负，表示 EU vs US 10Y 利差更弱，倾向压低 EUR fair value

## Fallback Rule

只有在 required raw inputs 缺失时，才允许 fallback：

- 优先 fallback 到 `valuation_context.fair_value_estimate`
- 否则输出 unavailable

显式字段：

- `fallback_applied`
- `fallback_reason`
- `availability_status`

## Out of Scope

本模型不包含：

- event / news / calendar 因子
- 黑箱模型
- regime-switching
- 参数自动调优

## Rollback

1. 回滚 [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
2. 回滚 [config.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/config.py) 的 `rrfv_*` 参数
3. 恢复旧 scalar path 为主路径
