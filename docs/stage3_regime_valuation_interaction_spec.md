# Stage 3 Regime x Valuation Interaction Spec

## Rule

Stage 3 当前实现采用：

- `favorable` regime: directional support
- `neutral` regime: weighting / cap，不是一票否决
- `short_eur_invalid` regime: veto

估值方向按 `mispricing_state` 解释：

- `rich_*` -> 支持 short EUR
- `cheap_*` -> 与 short EUR 冲突
- `near_fair` -> 只保留观察价值
- `unavailable` -> 无法建立 setup

## Canonical Output

当前通过 `SetupQualificationContract` 显式输出：

- `setup_regime_state`
- `setup_regime_confidence`
- `regime_valuation_alignment_state`
- `alignment_reason`
- `alignment_blocker`
- `alignment_downgrade`

## Decision Table

| Regime | Valuation | Output |
|---|---|---|
| favorable | rich_* | `aligned` |
| neutral | rich_* | `degraded` + `neutral_regime_caps_setup` |
| invalid | any | `blocked` + `regime_invalid` |
| favorable/neutral | cheap_* | `conflicted` + `valuation_regime_conflict` |
| any | unavailable | `unavailable` + `valuation_unavailable` |
| favorable/neutral | near_fair | `degraded` + `mispricing_not_significant` |

## Rollback

回滚时只需恢复 M3 内部的 alignment helper，并保留 Stage 2 valuation output。
