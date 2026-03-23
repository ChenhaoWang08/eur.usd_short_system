# Stage 2 Downstream Migration Plan

## Goal

让 M3 / M4 / M5 切到独立 valuation output，同时保持最小可运行性。

## Canonical Owner Shift

before:

- `research_snapshot.fair_value_estimate`
- `valuation_context`
- `legacy_manual_fallback`

after:

- `RatesRelativeFairValueOutput`

## Field Mapping

| Downstream module | Before | After | Compatibility posture |
|---|---|---|---|
| M3 | `research_snapshot.fair_value_estimate` | `valuation_output.fair_value_estimate` | `tactical_fair_value_proxy` retained |
| M3 | implicit scalar gap | `mispricing_gap / mispricing_zscore / mispricing_state` | `fair_value_proxy` retained |
| M4 | `context.research_snapshot.fair_value_estimate` and M3 proxy | `valuation_output.fair_value_estimate` primary | old zone mapping retained |
| M5 | indirect valuation via M4 | explicit `valuation_state / valuation_significance / valuation_fallback` | legacy gate fields retained |

## Deprecated-but-Retained

- `research_snapshot.fair_value_estimate`
- `valuation_context`
- `watchlist_item.fair_value_proxy`
- `watchlist_item.tactical_fair_value_proxy`

这些字段仍可存在，但不再是主真相来源。

## Fallback Posture

manual fair value 仅在以下条件下允许：

- Stage 2 required raw inputs 缺失

并且必须显式标记：

- `fallback_applied = true`
- `fallback_reason != null`

## Breakage Risk

- M1.5 / M2 仍有 legacy scalar 读取，这次 migration 不回头重写它们
- M4 zone 仍通过 M3 生成再 canonicalize，所以 research-side zone 仍保留 compatibility 影子

## Rollback

1. 回滚 valuation engine 与 config
2. 回滚 engine 对 valuation stage 的接入
3. 回滚 M3 / M4 / M5 的 `valuation_output` 读取
4. 保留 Stage 2 文档和 artifacts 作为回退证据
