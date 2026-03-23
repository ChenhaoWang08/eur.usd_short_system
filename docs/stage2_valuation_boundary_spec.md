# Stage 2 Valuation Boundary Spec

## Goal

Stage 2 只定义并建立独立估值主链，不回头重做 M0，也不扩展 workflow / M6。  
本阶段的 canonical owner 是独立估值引擎，而不是 `research_snapshot.fair_value_estimate` 或 `legacy_manual_fallback`。

建议模块命名：

- `RatesRelativeFairValueEngine`

建议 canonical output：

- `RatesRelativeFairValueOutput`

当前实现代码路径：

- [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)

## Current Baseline

当前 runtime 的 fair value 主路径仍不独立：

- live `research_snapshot.fair_value_estimate` 由 [lseg_workspace.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/lseg_workspace.py) 从 `manual_fair_value_estimate` 注入
- M3 在 [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py) 中将该字段包装为 `tactical_fair_value_proxy`
- 当 `fetch_log.manual_inputs.fair_value_estimate` 存在时，M3 明确进入 `legacy_manual_fallback`
- M4 在 [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py) 中仍会回读 `context.research_snapshot.fair_value_estimate`
- M5 当前不直接读取 scalar fair value，但通过 M4 zone 间接消费旧 valuation path

当前 frozen live baseline 证据来自：

- [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json)

该 baseline 中可观察到：

- `research_snapshot.fair_value_estimate = 0.95`
- `watchlist_item.tactical_fair_value_proxy.valuation_mode = legacy_manual_fallback`
- `watchlist_item.tactical_fair_value_proxy.source_reference = research_snapshot.fetch_log.manual_inputs.fair_value_estimate`

## Boundary

### Canonical ownership

Stage 2 后，fair value ownership 必须转移到：

- `RatesRelativeFairValueEngine`
- `RatesRelativeFairValueOutput`

以下内容不再是 canonical owner：

- `research_snapshot.fair_value_estimate`
- `watchlist_item.tactical_fair_value_proxy.proxy_value` 直接等于 manual scalar 的路径
- `legacy_manual_fallback`

### Boundary with M0

M0 只提供 raw observables，不拥有估值结论。

Stage 2 valuation engine 允许消费的最小输入来自 M0 等价 raw observables：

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

以下内容不得作为 valuation engine 输入 owner：

- event / calendar / override 语义
- regime / gate / workflow 语义
- narrative 字段
- manual scalar fair value 作为默认主输入

## Input Contract

### Input source mapping

Stage 2 规范化别名与当前 runtime 字段的映射如下：

| Stage 2 alias | Current runtime source |
|---|---|
| `ECB_OIS_3M` | `research_snapshot.ecb_ois_3m_change_bp` |
| `ECB_OIS_1Y` | `research_snapshot.ecb_ois_1y_change_bp` |
| `FED_OIS_3M` | `research_snapshot.fed_ois_3m_change_bp` |
| `FED_OIS_1Y` | `research_snapshot.fed_ois_1y_change_bp` |
| `EU_2Y` | `research_snapshot.eu_2y_yield_bp` |
| `US_2Y` | `research_snapshot.us_2y_yield_bp` |
| `EU_10Y` | `research_snapshot.eu_10y_yield_bp` |
| `US_10Y` | `research_snapshot.us_10y_yield_bp` |
| `EURUSD_SPOT` | `research_snapshot.eurusd_spot` |
| `REALIZED_VOL` | `research_snapshot.eurusd_realized_vol_pct` |
| `IMPLIED_VOL` | `research_snapshot.eurusd_implied_vol_pct` |

说明：

- 当前 schema 提供的是 OIS change 和 yield level，不是单独命名成 `x1 / x2 / x3`
- Stage 2 engine 负责把 raw observables 规范化为特征
- 这一步不要求改动 M0 schema，只要求 valuation engine 明确 own 这个映射

## Output Contract

`RatesRelativeFairValueOutput` 至少必须包含以下字段：

| 字段 | 含义 |
|---|---|
| `fair_value_estimate` | 模型隐含公允值 |
| `fair_value_band_low` | 公允区间下沿 |
| `fair_value_band_high` | 公允区间上沿 |
| `mispricing_gap` | `spot - fair_value` |
| `mispricing_zscore` | 标准化偏离 |
| `mispricing_state` | 偏离状态 |
| `model_confidence` | 模型置信度 |
| `model_version` | 模型版本 |
| `feature_snapshot` | 当前 `x1 / x2 / x3` |
| `coefficient_snapshot` | 当前模型系数 |
| `estimation_window` | 估计窗口 |
| `fallback_applied` | 是否触发 fallback |
| `fallback_reason` | fallback 原因 |

推荐附加字段：

- `contract_version`
- `source_reference`
- `availability_status`
- `freshness_status`
- `provenance`

## Feature Responsibility

Stage 2 valuation engine owns the following feature definitions:

```text
x1 = (ECB_OIS_1Y - ECB_OIS_3M) - (FED_OIS_1Y - FED_OIS_3M)
x2 = EU_2Y - US_2Y
x3 = EU_10Y - US_10Y
```

在当前 runtime 字段命名下，对应为：

```text
x1 = (ecb_ois_1y_change_bp - ecb_ois_3m_change_bp)
   - (fed_ois_1y_change_bp - fed_ois_3m_change_bp)

x2 = eu_2y_yield_bp - us_2y_yield_bp
x3 = eu_10y_yield_bp - us_10y_yield_bp
```

Stage 2 engine 必须 own：

- 原始输入到特征的映射
- 数据时间对齐规则
- 缺失值处理
- fallback 触发条件
- 特征可回放性

## Downstream Interfaces

### M3 interface

M3 后续应从 `RatesRelativeFairValueOutput` 读取：

- `fair_value_estimate`
- `mispricing_gap`
- `mispricing_zscore`
- `mispricing_state`
- `fair_value_band_low`
- `fair_value_band_high`
- `model_confidence`
- `fallback_applied`
- `fallback_reason`

M3 canonical owner 不再是：

- `legacy_manual_fallback`
- `research_snapshot.fair_value_estimate`

保留兼容：

- `tactical_fair_value_proxy`
- `fair_value_proxy`

但它们应降级为 adapter / compatibility surface，而不是主真相来源。

### M4 interface

M4 后续应优先从独立 valuation output 读取：

- `fair_value_estimate`
- `fair_value_band_low`
- `fair_value_band_high`
- `mispricing_state`
- `fallback_applied`

M4 的 `research_soft_target` 不应继续以 legacy tactical proxy 或 `research_snapshot.fair_value_estimate` 为默认主来源。

### M5 interface

M5 后续至少应显式读取：

- `mispricing_state`
- `mispricing_gap`
- `mispricing_zscore`
- `model_confidence`
- `fallback_applied`
- `fallback_reason`

M5 不重新拥有 valuation policy，但必须能识别：

- valuation significance
- valuation quality
- fallback status

## Compatibility / Migration Note

Stage 2 迁移原则：

1. 先建立独立 valuation engine 和 canonical output
2. 再让 M3 / M4 / M5 切到该 output
3. 最后才考虑清理 legacy scalar path

兼容期允许保留：

- `research_snapshot.fair_value_estimate`
- `watchlist_item.tactical_fair_value_proxy`
- `watchlist_item.fair_value_proxy`
- M4 `research_soft_target` 的旧 fallback

但兼容期要求：

- manual scalar 只能是显式 fallback
- `fallback_applied` 和 `fallback_reason` 必须结构化可见
- canonical path 与 compatibility path 必须可区分

## Out-of-Scope Note

本阶段不重新拥有以下逻辑：

- M0 边界整改
- event / news / calendar 因子
- workflow / M6
- gate 参数调优
- 黑箱模型

本阶段也不重写 M1.5 / M2 的 regime / episode 逻辑。  
但需要记录一个已知风险：

- 当前 [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py) 和 [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py) 仍直接读取 `research_snapshot.fair_value_estimate`

因此，Stage 2 的最小迁移姿态应是：

- canonical owner 切到独立 valuation engine
- 如需保持最小可运行性，可用 compatibility adapter 将 engine 输出镜像给旧 scalar consumers
- 但 manual fair value 不再是 source of truth

## Implementation Status

Stage 2 当前已落地到代码，运行期会在 M0 之后新增：

- `Stage 2 Valuation Mainline`

该 stage 的 canonical snapshot 为：

- `WorkflowResult.valuation_output`
- `stage_snapshots["Stage 2 Valuation Mainline"]`

当前 replay 正例运行证据：

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

当前 fallback 单体运行证据：

- [rrfv_fallback_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/rrfv_fallback_output.json)

## Risks

- 当前 raw observable 命名是 `*_change_bp / *_yield_bp`，而不是 Stage 2 checklist 里的 level aliases；实现时必须明确映射，避免隐式改名造成漂移。
- M1.5 / M2 仍有 legacy scalar fair value 读取；如果 Stage 2 只迁 M3 / M4 / M5，需要显式记录这是一条保守 migration boundary，而不是假装 repo 已彻底脱离旧 scalar。
- 当前 live baseline 明确存在 `legacy_manual_fallback`，所以 Stage 2 regression 必须验证 canonical path truly replaces it on standard runs。

## Rollback

如果 Task 2 之后的实现不稳定，Stage 2 的回滚原则应是：

1. 回滚 valuation engine 与 downstream adapter 改动
2. 保留现有 `tactical_fair_value_proxy` / `execution_reference_zone` contract surfaces
3. 恢复 M3 / M4 / M5 对旧路径的读取
4. 保留 Stage 2 文档证据，用于说明为何回退

Task 1 当前只是 spec 文档，无需代码回滚。
