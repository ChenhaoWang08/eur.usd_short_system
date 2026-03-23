# Stage 3 M3 Setup Qualification Spec

## Goal

把 M3 从 `watchlist proxy` 升级为真正的 `setup qualification` owner。

## Canonical Surface

- `watchlist_item.setup_contract`

## Current State Mapping

| setup_state | meaning |
|---|---|
| `blocked` | 有硬 blocker，不可推进 |
| `observation` | 可观察，但不进入 watchlist 推进 |
| `watchlist` | 可继续观察与跟踪 |
| `qualified` | setup 成立但还未到 draftable |
| `draftable` | setup 已足以支持 M4/M6 草稿推进 |

## Tier Rule

- `none`
- `starter`
- `half`

当前实现：

- `high_priority + aligned + zone ready + ticketable episode -> draftable`
- `high_priority but not fully ready -> qualified`
- `on -> watchlist`
- `off -> observation`

## Blockers / Downgrades

blockers:

- `valuation_unavailable`
- `regime_invalid`
- `valuation_regime_conflict`
- `episode_not_progressible`
- `episode_not_aligned`

downgrades:

- `neutral_regime_caps_setup`
- `episode_alignment_mixed`
- `iv_not_supportive`
- `valuation_fallback`
- `basis_deviation_flag`
- `mispricing_not_significant`
