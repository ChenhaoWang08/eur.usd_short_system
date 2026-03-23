# Contract Resolution Readout

## 目标问题

回答以下 3 个问题：

1. `6EH6` 是按什么规则被选为 `front_contract`？
2. 为什么 `days_to_expiry = 0` 仍然 `eligible`？
3. 当前是否有主连 / 主力合约逻辑？

## 代码路径

- contract discovery / selection:
  - [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py#L242)
- execution snapshot materialization:
  - [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py#L121)
- M0 admission:
  - [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py#L20)
- expiry blocker:
  - [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py#L285)
- M6 admission expiry check:
  - [m6_execution_risk_ticket.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m6_execution_risk_ticket.py#L192)

## 当前规则说明

### Q1. `6EH6` 是按什么规则被选为 `front_contract`？

当前规则不是“主力/主连”，而是：

- 如果显式传入 `contract_month`：
  - 直接取 `details[0]`
- 否则：
  - 拉回所有 `ContractDetails`
  - 按 expiry 升序排序
  - 返回第一个 `expiry >= today` 的合约
  - 如果全都早于 today，返回排序后的第一个

也就是说，当前规则本质上是：

- `earliest non-expired contract by expiry date`
- 不是：
  - 主连
  - 成交量最大
  - 持仓量最大
  - rollover-aware front-month governance

### Q2. 为什么 `days_to_expiry = 0` 仍然 `eligible`？

因为 `days_to_expiry` 根本不在 M0 admission 判定里。

当前 M0 `eligible` 只看：

- research / execution snapshot 是否已构造
- freshness
- live IV 是否缺失

M0 不看：

- `days_to_expiry`
- `contract_too_close`
- execution quote quality

所以当前链路是：

1. IBKR adapter 仍返回 `6EH6`
2. `days_to_expiry = max(0, expiry - today)`，因此同日到期时得到 `0`
3. M0 仍给 `admission_status = eligible`
4. 到 M5 才被判成 `contract_too_close`

### Q3. 当前是否有主连 / 主力合约逻辑？

没有。

当前仓库里没有看到：

- continuous contract mapping
- volume / open interest rank
- roll schedule
- candidate contract ranking output
- `roll_rule_applied`
- `selected_contract_status`

## 运行证据

来自 frozen baseline `artifacts/stage1/final1_5_live_baseline_last_success.json`：

- `front_contract = 6EH6`
- `expiry = 2026-03-16`
- `days_to_expiry = 0`
- `m0_contract.admission_status = eligible`
- `gatekeeping_decision.decision_contract.blocker_reasons` 包含：
  - `contract_too_close`

这组证据直接说明：

- same-day expiry contract 可以穿过 M0
- expiry 问题不是在 selection/admission 边界被拦住
- 而是在 M5 gate 才第一次硬阻断

## 影响范围

- IBKR execution snapshot
- M0 eligibility perception
- M5 gate blockers
- M6 admission preconditions
- workflow progression timing

## 明确缺口

1. 没有 candidate contract 审计面
2. 没有显式 roll guard
3. same-day expiry 仍可被当作 selected front contract
4. `days_to_expiry = 0` 在 M0 不构成 non-eligible
5. 合约选择与 gate 拦截发生在不同层，导致“先 eligible、后 red”语义分裂

## 结论

- `6EH6` 当前是按“最早未过期合约”选出来的，不是主力逻辑
- `days_to_expiry = 0` 仍然 `eligible`，因为 M0 不看 expiry
- 当前没有主连 / 主力合约 / roll governance

## 风险

- 运行链路会把 same-day expiry 合约当成正常 execution reference 带入下游
- owner 很难从当前输出一眼看出 selection rule，只能事后读代码

## Rollback

- 本 readout 只记录现状，无代码变更
- rollback verification:
  - `No rollback needed`

