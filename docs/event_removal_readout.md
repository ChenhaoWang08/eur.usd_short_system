# Historical-Only Notice (PR-6A)

This document is retained for audit lineage only. Event is removed from the active M0->M6 runtime chain.

# Event Removal Readout

## 目标

完成 Task 6 `Remove Event From M0`，把 event 结构与默认逻辑从 M0 boundary 中移出。

## 代码路径

- raw event injection:
  - [lseg_workspace.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/lseg_workspace.py)
- M0 event normalization:
  - [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- downstream consumers:
  - [m1_event_driver.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_event_driver.py)
  - [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py)
  - [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py)
  - [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
  - [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
  - [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)

## 修改内容

### 1. M0 canonical market snapshot 不再携带 event

`research_market_snapshot` 不再包含：

- `event_name`
- `hours_to_event`
- `event_bias`
- `event_override`
- `event_override_applied`

### 2. 新增 `event_context` sidecar

event 被显式收口到 `event_context`：

- `availability_status`
- `event_name`
- `hours_to_event`
- `event_bias`
- `source_reference`
- `event_override`
- `override_log`

### 3. live defaults 被规范成 missing，而不是继续污染 M0

当 raw LSEG payload 只是默认：

- `Live market snapshot`
- `999h`
- `0.0 bias`

且 `fetch_log.missing_fields` 明确表明 event fields 缺失时，M0 会输出：

- `event_context.availability_status = missing`
- `event_name = null`
- `hours_to_event = null`
- `event_bias = null`

### 4. 下游 consumer map

- M1
  - 从 `event_context.hours_to_event` 读 event window
- M1.5
  - 从 `event_context.event_bias` 读 regime 冲突与 invalidation bias
- M2
  - 从 `event_context.event_bias / event_name` 读 episode invalidation 与 next catalyst
- M4
  - 从 `event_context.event_name / hours_to_event` 生成 event risk note
- M5
  - 从 `event_context.hours_to_event` 计算 event proximity
- engine
  - 从 `event_context.override_log / event_override` 生成 override audit

## Before / After

### Before

Frozen baseline [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json) 中，M0 research snapshot 直接带着：

- `event_name = Live market snapshot`
- `hours_to_event = 999`
- `event_bias = 0.0`

这会把“没有 event bridge”的情况伪装成中性 event。

### After

After-state sample [post_stage1_event_context_missing.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_event_context_missing.json) 显示：

- `research_market_snapshot` 不再有 event fields
- `event_context.availability_status = missing`
- `event_context.event_name = null`
- `event_context.hours_to_event = null`

这说明：

- `Live market snapshot / 999h` 已不再出现在 M0 market snapshot
- M0 输出中 event 已从 canonical market boundary 移除

## 下游影响说明

- 当前没有删除 event 消费
- 只是把消费入口统一迁到 `event_context`
- 因此 Stage 1 没有改 event 驱动业务阈值，只是修正 boundary owner

## 后续需要适配的模块清单

Stage 1 已完成直接 consumer 的最小适配。后续如果继续升级，需要重点关注：

- any external consumer still reading `research_snapshot.event_*`
- docs / replay fixtures that still把 event 当成 M0 field

## 验证命令

```bash
pytest -q tests/unit/test_m0_contract.py tests/unit/test_m1_driver_contract.py tests/unit/test_regime_decision_contract.py tests/unit/test_episode_state_contract.py
pytest -q
```

## 测试结果

- Stage 1 direct consumers
  - pass
- full suite
  - `111 passed`

## 风险

- raw `LSEGResearchSnapshot` 仍然保留 event 字段，因为 adapter 输入层尚未重写；Stage 1 修的是 M0 boundary，不是 raw adapter schema。
- downstream 当前对 missing event 的处理是“sidecar missing + neutralized use”，不是重新引入 event strategy。

## Rollback

推荐回滚方式：

- revert Stage 1 event-removal commit

本地回滚文件：

- [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- [m1_event_driver.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_event_driver.py)
- [m1_5_regime_layer.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m1_5_regime_layer.py)
- [m2_thesis_state_machine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m2_thesis_state_machine.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)

rollback verification:

- event only moved to sidecar; reverting the listed files restores old wide-boundary path
- no independent M3/M4/M5 parameter change was introduced
