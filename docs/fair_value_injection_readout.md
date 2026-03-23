# Fair Value Injection Readout

## 目标问题

回答以下问题：

8. `fair_value_estimate` 为什么属于 M0 `research_snapshot`？

## 代码路径

- fair value injection point:
  - [lseg_workspace.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/lseg_workspace.py#L130)
- M1.5 consumption:
  - [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py#L30)
- M2 consumption:
  - [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py#L106)
- M3 consumption:
  - [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py#L317)
- M4 fallback consumption:
  - [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py#L203)

## 当前规则说明

当前 `fair_value_estimate` 不是真 live 市场数据字段，而是由 LSEG live adapter 直接从配置注入：

- `fair_value_estimate = float(self.config.manual_fair_value_estimate)`

随后它被作为 `LSEGResearchSnapshot` 的普通字段返回，因此自然落进了 `CanonicalMarketContext.research_snapshot`。

换句话说，当前它之所以“属于 M0 research_snapshot”，不是因为它本来是 M0 边界应有字段，而是因为：

- live adapter 在构造 research snapshot 时就把它塞进去了
- M0 只负责搬运，没有再做 owner-level 拆分

## 运行证据

来自 frozen baseline `artifacts/stage1/final1_5_live_baseline_last_success.json`：

- `research_snapshot.fair_value_estimate = 0.95`
- `research_snapshot.fetch_log.manual_inputs.fair_value_estimate = 0.95`
- `research_snapshot.notes` 包含：
  - `fair_value_estimate sourced from manual research input = 0.9500.`

同一份 artifact 里，下游消费也直接可见：

- M1.5:
  - `decision_contract.evidence_inputs.fair_value_estimate = 0.95`
  - `price_gap = eurusd_spot - fair_value_estimate`
- M2:
  - `price_gap = research.eurusd_spot - research.fair_value_estimate`
- M3:
  - `valuation_mode = legacy_manual_fallback`
  - `source_reference = research_snapshot.fetch_log.manual_inputs.fair_value_estimate`
- M4:
  - `research_soft_target = 0.95`

## 影响范围

- M0:
  - manual fair value 被包装成 research snapshot 普通字段
- M1.5:
  - 影响 regime `price_gap`
- M2:
  - 影响 episode mispricing / invalidation logic
- M3:
  - 直接影响 tactical proxy source
- M4:
  - 影响 valuation reference / soft target

也就是说，这不是孤立字段，而是整条中游链的公共输入。

## 为什么这不该属于 M0

M0 作为 boundary，本应只负责：

- research market snapshot
- execution market snapshot
- integrity / freshness / provenance

`fair_value_estimate` 当前的性质却是：

- manual input
- non-market
- valuation anchor
- 会影响 regime / episode / watchlist / draft 语义

因此它更像：

- valuation context
- 或上游研究判断输入

而不是 M0 market boundary 的组成部分。

## 明确缺口

1. manual valuation anchor 被混进了 market snapshot
2. owner 边界不清，M0 看起来像在携带 valuation truth
3. 下游很难区分“live market data”与“manual valuation input”
4. M3 canonicalization 后，`fair_value_estimate` 仍然通过兼容路径反向主导下游

## 结论

- `fair_value_estimate` 之所以现在属于 `M0 research_snapshot`，是因为 live adapter 直接把它注入进 `LSEGResearchSnapshot`
- 这是一条结构性边界错误，不是单个字段命名问题

## 风险

- owner 会误以为 `fair_value_estimate` 是 research market snapshot 的天然组成部分
- 后续如果不先迁出，就很难把 M0 真正收缩成 market boundary

## Rollback

- 本 readout 只记录现状，无代码变更
- rollback verification:
  - `No rollback needed`

