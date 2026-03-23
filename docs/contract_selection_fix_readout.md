# Contract Selection Fix Readout

## 目标

完成 Task 4 `Contract Selection / Roll Guard Fix`，让 execution reference contract 的选择与资格状态变得可审计，并且让 `days_to_expiry = 0` 不再默认 `eligible`。

## 代码路径

- contract discovery / selection:
  - [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py)
- execution snapshot structure:
  - [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- M0 contract gating:
  - [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)

## 修改内容

### 1. IBKR execution snapshot 增加 contract selection 审计字段

当前 `IBKRExecutionSnapshot` 现在显式输出：

- `candidate_contracts`
- `contract_selection_mode`
- `selected_contract`
- `selected_contract_expiry`
- `days_to_expiry`
- `execution_contract_status`
- `roll_rule_applied`

### 2. IBKR adapter 显式记录 selection mode

`_resolve_contract_details()` 现在不再只返回选中合约，还返回：

- ordered candidate list
- selection mode

当前 mode 包括：

- `explicit_contract_month`
- `expiry_ascending_first_non_expired`
- `expiry_ascending_fallback_oldest`

### 3. M0 前移 execution contract eligibility

`DataAdapterLayer.run()` 现在会先把 execution side 归一化成 `execution_market_snapshot`，再根据 `days_to_expiry` 派生：

- `eligible`
- `roll_required`
- `too_close_to_expiry`
- `expired_or_same_day_expiry`
- `missing_days_to_expiry`

并且当前明确前移阻断：

- `days_to_expiry = 0` -> `expired_or_same_day_expiry` -> M0 hard block
- `days_to_expiry is None` -> `missing_days_to_expiry` -> M0 hard block

## Before / After

### Before

Frozen baseline [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json) 显示：

- `front_contract = 6EH6`
- `expiry = 2026-03-16`
- `days_to_expiry = 0`
- `m0_contract.admission_status = eligible`

也就是说：

- same-day expiry contract 可以穿过 M0
- 合约选择规则不可直接从输出审计

### After

After-state sample [post_stage1_same_day_expiry_error.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_same_day_expiry_error.json) 显示：

- `selected_contract = 6EH6`
- `days_to_expiry = 0`
- `execution_contract_status = expired_or_same_day_expiry`
- `roll_rule_applied = same_day_or_expired_contract_block`
- `m0_contract.admission_status = blocked`

正常 path sample [post_stage1_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_replay_output.json) 显示：

- `candidate_contracts` / `selected_contract` / `selected_contract_expiry` 已可序列化
- `execution_contract_status = eligible`

## 最低要求对应结果

- `candidate_contracts`
  - `done`
- `contract_selection_mode`
  - `done`
- `selected_contract`
  - `done`
- `selected_contract_expiry`
  - `done`
- `days_to_expiry`
  - `done`
- `execution_contract_status`
  - `done`
- `roll_rule_applied`
  - `done`
- `days_to_expiry = 0` 不再默认 `eligible`
  - `done`

## 验证命令

```bash
pytest -q tests/unit/test_m0_contract.py
pytest -q
```

## 测试结果

- `tests/unit/test_m0_contract.py`
  - pass
- `pytest -q`
  - `111 passed`

## 风险

- 当前仍然没有“主连 / 主力 / 成交量 / 持仓量”治理逻辑，仍是 expiry-order selection，只是现在可审计且有 roll guard。
- `roll_required` / `too_close_to_expiry` 当前仍是可见状态，不是自动 roll 执行。
- baseline before/after 不是同一秒 live rerun，而是 frozen live baseline 对比 Stage 1 sample artifact。

## Rollback

推荐回滚方式：

- 在独立 PR / commit 里执行 `git revert <stage1-contract-selection-commit>`

如果只在工作区本地回退，需谨慎恢复：

- [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py)
- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- [test_m0_contract.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_m0_contract.py)

rollback verification:

- same-day expiry blocking 的证据只依赖上面 4 个文件
- 其余模块只消费新的 structured fields，不拥有 selection rule

