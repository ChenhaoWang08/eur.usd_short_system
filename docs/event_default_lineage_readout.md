# Historical-Only Notice (PR-6A)

This document is retained for audit lineage only. Event is removed from the active M0->M6 runtime chain.

# Event Default Lineage Readout

## 目标问题

回答以下 2 个问题：

6. 为什么没有 event bridge 时要写入 `Live market snapshot` 和 `999h`？
7. 下游哪些模块消费了这些 event defaults？

## 代码路径

- event default injection:
  - [lseg_workspace.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/lseg_workspace.py#L135)
- M1 consumption:
  - [m1_event_driver.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_event_driver.py#L93)
- M1.5 consumption:
  - [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py#L47)
- M2 consumption:
  - [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py#L112)
- M4 consumption:
  - [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py#L113)
- M5 consumption:
  - [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py#L387)

## 当前规则说明

### Q6. 为什么没有 event bridge 时要写入 `Live market snapshot` 和 `999h`？

因为当前 LSEG live adapter 在没有 `EventOverride` 时，不会让 event 字段留空，而是主动写入一组 neutral defaults：

- `event_name = "Live market snapshot"`
- `hours_to_event = 999.0`
- `event_bias = 0.0`

同时还会把这些字段记入：

- `missing_fields`
- `notes`

当前逻辑的隐含目的，是给下游一个“可运行的 event 占位上下文”，避免 event 字段为空。

### Q7. 下游哪些模块消费了这些 event defaults？

当前 baseline 中至少有这些明确消费者：

| 模块 | 消费字段 | 作用 |
|---|---|---|
| M1 | `hours_to_event`, `event_name` | 计算 `event_window_active`，并向下游传播 `event_name` |
| M1.5 | `event_bias` | 进入 regime invalidation / conflict 判断 |
| M2 | `event_bias`, `event_name` | 进入 episode invalidation evidence 与 `next_catalyst` |
| M4 | `event_name`, `hours_to_event` | 写入 `event_invalidation` 与 `event_risk_note` |
| M5 | `hours_to_event` | 计算 `event_proximity_state` |

## 运行证据

来自 frozen baseline `artifacts/stage1/final1_5_live_baseline_last_success.json`：

- `research_snapshot.event_name = "Live market snapshot"`
- `research_snapshot.hours_to_event = 999`
- `research_snapshot.event_bias = 0`
- `research_snapshot.fetch_log.missing_fields` 包含：
  - `event_name`
  - `hours_to_event`
  - `event_bias`
- `research_snapshot.notes` 包含：
  - `Event metadata is using neutral live defaults because no event-calendar bridge is wired and no Event Override was provided.`

同一份 artifact 中，下游消费也直接可见：

- M1:
  - `event_driver_pack.event_name = "Live market snapshot"`
  - `event_window_active = false`
- M1.5:
  - `decision_contract.evidence_inputs.research_event_bias = 0`
- M2:
  - `episode_snapshot.next_catalyst = "Live market snapshot"`
- M4:
  - `event_invalidation` 引用了 `Live market snapshot`
  - `event_risk_note` 里出现 `hours_to_event=999.0`
- M5:
  - `event_proximity_state = far`

## 影响范围

- M0:
  - event default 作为 `research_snapshot` 正常字段进入边界
- M1 / M1.5 / M2:
  - 事件默认值直接参与 driver / regime / episode 语义
- M4 / M5:
  - 事件默认值继续参与 draft note 与 gate timing

## 明确缺口

1. event 缺失没有在边界上保持缺失，而是被默认值覆盖
2. downstream 很容易把 `999h / Live market snapshot / bias=0` 当成真实 event context
3. M0 承载了 event fallback 逻辑，边界过宽
4. event default 的传播范围已经超过 M0，本质上污染到了 M1-M5

## 结论

- 当前没有 event bridge 时，系统确实会自己制造一组 neutral event defaults
- 这些 defaults 不是停留在 M0 内部，而是被 M1、M1.5、M2、M4、M5 明确消费

## 风险

- owner 很难从顶层结果区分“真没有事件”与“事件桥没接上但系统自己补了默认值”
- `event_proximity_state = far` 可能只是 `999h` 的产物，不是经过真实 event source 验证的时间窗

## Rollback

- 本 readout 只记录现状，无代码变更
- rollback verification:
  - `No rollback needed`
