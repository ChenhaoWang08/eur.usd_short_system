# Stage 2 Mispricing Layer Spec

## Goal

把 fair value 转成 M3/M4/M5 可直接消费的结构化交易语义。

## Canonical Output Fields

- `fair_value_estimate`
- `fair_value_band_low`
- `fair_value_band_high`
- `mispricing_gap`
- `mispricing_zscore`
- `mispricing_state`
- `model_confidence`
- `model_version`
- `feature_snapshot`
- `coefficient_snapshot`
- `estimation_window`
- `fallback_applied`
- `fallback_reason`

## Band Derivation Rule

优先级：

1. `eurusd_realized_vol_pct`
2. `eurusd_implied_vol_pct`
3. config floor

当前实现：

```text
daily_sigma = spot * (vol_pct / 100) / sqrt(252)
band_half_width = max(daily_sigma * rrfv_band_sigma_multiplier, rrfv_min_band_half_width)
```

若进入 fallback 且缺少 vol：

- 使用 `rrfv_fallback_band_half_width`

## Z-Score Rule

```text
mispricing_zscore = mispricing_gap / band_half_width
mispricing_gap = spot - fair_value_estimate
```

## Mispricing State Rule

阈值：

- `medium = 1.0`
- `large = 2.0`

状态：

- `rich_large`
- `rich_medium`
- `rich_small`
- `near_fair`
- `cheap_small`
- `cheap_medium`
- `cheap_large`
- `unavailable`

## Confidence Rule

base:

- `0.70`

adjustments:

- realized vol present: `+0.10`
- implied vol present: `+0.10`
- stale research: `-0.10`
- fallback applied: `-0.45`

最后 clamp 到 `[0, 1]`。

## Downstream Consumption

- M3 读取 `fair_value_estimate / mispricing_gap / mispricing_zscore / mispricing_state`
- M4 读取 `fair_value_estimate`
- M5 读取 `mispricing_state / mispricing_zscore / fallback_applied`
