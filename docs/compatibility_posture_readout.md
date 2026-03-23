# Compatibility Posture Readout

## 目标

完成 Task 8 `Compatibility Posture Freeze`，把 canonical / alias / compatibility-only 的姿态明确写死。

## 结论

### 1. `EpisodeSnapshot` 是否 canonical

- `Yes`
- canonical runtime subject 是：
  - `EpisodeState`
  - `EpisodeSnapshot`

### 2. `ThesisState` 是否 compatibility only

- `Yes`
- 当前实现仍保留：
  - `ThesisState = EpisodeState`
  - `ThesisSnapshot = EpisodeSnapshot`
  - `ThesisStatus = EpisodeStatus`
- 但这三者是 compatibility alias，不是 canonical owner

### 3. `episode_invalidation` 与 `thesis_invalidation` 的关系

- `thesis_invalidation` 是 compatibility alias
- canonical field 是：
  - `episode_invalidation`

当前实现中：

- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py) 仍通过 property 保留 `thesis_invalidation`

### 4. `execution_reference_zone` 与 `research_entry_zone` 的关系

- canonical execution-reference surface:
  - `execution_reference_zone`
- retained compatibility mapping:
  - `research_entry_zone`

当前姿态：

- `research_entry_zone` 仍保留，用于兼容与过渡
- 但不得再视为 canonical owner

## Stage 1 相关 compatibility 结论

### M0 canonical

- `research_market_snapshot`
- `execution_market_snapshot`
- `integrity_contract`

### M0 retained aliases / bridges

- `research_snapshot`
  - retained naming alias, now points to stripped `ResearchMarketSnapshot`
- `execution_snapshot`
  - retained naming alias
- `m0_contract`
  - retained compatibility alias to `integrity_contract`
- `event_context`
  - sidecar bridge for downstream event consumers
- `valuation_context`
  - sidecar bridge for downstream valuation consumers

### 保留只是为了兼容的字段 / surfaces

- `ThesisState`
- `ThesisSnapshot`
- `ThesisStatus`
- `thesis_invalidation`
- `research_entry_zone`
- raw `LSEGResearchSnapshot.fair_value_estimate`
- raw `LSEGResearchSnapshot.event_*`

### 后续应废弃的字段 / surfaces

- M0 boundary 上的 `research_snapshot.event_*`
- M0 boundary 上的 `research_snapshot.fair_value_estimate`
- `research_entry_zone` 作为 perceived owner 的用法
- `Thesis*` 作为 canonical doc term 的用法

## 证据

- runtime canonical episode output:
  - `episode_snapshot`
- implementation alias exports:
  - [__init__.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/__init__.py)
  - [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- M4 canonical vs compatibility:
  - [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- current M0 after-state:
  - [post_stage1_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_replay_output.json)

## 风险

- compatibility alias 仍然很多，后续如果文档或调用方重新把 alias 当 canonical，会再次引起 owner drift。
- `research_snapshot` 这个命名 alias 仍存在，虽然内容已经 stripped，代码审阅时容易被误读成旧 LSEG snapshot。

## Rollback

本 readout 不改代码语义，只冻结书面 posture。

如果后续 owner 决定撤回 freeze：

- 保留实现 alias
- 撤回文档中的 canonical-only 结论

rollback verification:

- `No runtime rollback needed`

