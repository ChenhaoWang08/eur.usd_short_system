# Stage 2 Feature Engineering Spec

## Goal

为 `RatesRelativeFairValueEngine` 提供可解释、可回放、可审计的三因子特征链，不让 `manual fair value` 再承担主路径估值来源。

代码路径：

- [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)

## Canonical Feature Set

```text
x1 = (ECB_OIS_1Y - ECB_OIS_3M) - (FED_OIS_1Y - FED_OIS_3M)
x2 = EU_2Y - US_2Y
x3 = EU_10Y - US_10Y
```

当前 runtime 字段映射：

| Feature | Runtime source |
|---|---|
| `x1` | `(ecb_ois_1y_change_bp - ecb_ois_3m_change_bp) - (fed_ois_1y_change_bp - fed_ois_3m_change_bp)` |
| `x2` | `eu_2y_yield_bp - us_2y_yield_bp` |
| `x3` | `eu_10y_yield_bp - us_10y_yield_bp` |

## Raw Input Contract

最低输入：

- `eurusd_spot`
- `ecb_ois_3m_change_bp`
- `ecb_ois_1y_change_bp`
- `fed_ois_3m_change_bp`
- `fed_ois_1y_change_bp`
- `eu_2y_yield_bp`
- `us_2y_yield_bp`
- `eu_10y_yield_bp`
- `us_10y_yield_bp`

可选辅助输入：

- `eurusd_realized_vol_pct`
- `eurusd_implied_vol_pct`

## Time Alignment Rule

Stage 2 MVP 不做多时点重采样。  
所有特征使用同一份 `CanonicalMarketContext.research_market_snapshot` 的 `as_of` 切面。

这意味着：

- 特征时间对齐规则是 `single-snapshot aligned`
- 不引入滚动窗口拼接
- 不引入额外新闻或 event bridge 时间语义

## Missingness Rule

若任一最低输入为 `null`、`NaN`、`inf` 或非有限数：

- canonical 特征不可计算
- engine 先检查 `valuation_context.fair_value_estimate`
- 若存在，则进入显式 fallback
- 若不存在，则输出 `availability_status = unavailable`

结构化可见字段：

- `fallback_applied`
- `fallback_reason`
- `availability_status`
- `provenance.missing_inputs`

## Sample Replay Values

基于 [positive_typical_mispricing.json](/Users/chenhaowang/Desktop/futsthuil/tests/replay/fixtures/positive_typical_mispricing.json) 的当前回放：

- `x1 = -2.0`
- `x2 = -195.0`
- `x3 = -175.0`

对应运行证据：

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

## Fallback Note

Stage 2 允许 fallback，但只作为显式 compatibility path：

- source: `research_snapshot.fair_value_estimate`
- reason: `required_inputs_missing:<field list>`

该路径不能再被称为 canonical valuation path。

## Rollback

如需回退 Stage 2 特征链：

1. 回滚 [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
2. 回滚 [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py) 对 valuation stage 的接入
3. 恢复 M3 / M4 / M5 对旧 valuation path 的读取
