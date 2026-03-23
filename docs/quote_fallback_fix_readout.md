# Quote Fallback Fix Readout

## 目标

完成 Task 5 `Quote Fallback Transparency Fix`，让 execution quote fallback 不再只能通过 notes 才能看出来。

## 代码路径

- quote normalization:
  - [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py)
- execution snapshot contract:
  - [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- M0 snapshot assembly:
  - [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)

## 修改内容

`IBKRExecutionSnapshot` 现在显式带出：

- `live_quote_available`
- `bid_ask_snapshot_available`
- `quote_reference_type`
- `quote_quality_status`
- `fallback_applied`
- `fallback_reason`
- `execution_price_reference`

并且 `fetch_log` 中同步记录同名字段，避免只靠自由文本 `notes` 判别。

## Before / After

### Before

Frozen baseline [final1_5_live_baseline_last_success.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/final1_5_live_baseline_last_success.json) 中，quote fallback 主要依赖：

- `execution_snapshot.notes`
- `execution_snapshot.fetch_log.missing_fields = [ask, bid, last]`

问题是：

- `bid/ask/last` 已被回填成 bar close
- 下游如果不读 notes，很难知道它不是真实 live quote

### After

After-state sample [post_stage1_quote_fallback_context.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_quote_fallback_context.json) 显示：

- `quote_reference_type = historical_bar_close`
- `quote_quality_status = fallback_bar_close`
- `fallback_applied = true`
- `fallback_reason = bid_ask_last_missing`
- `execution_price_reference = historical_bar_close`

这意味着：

- 下游无需读 notes
- 单看结构化字段就能识别 quote 质量

## 下游兼容说明

保留不变：

- `bid`
- `ask`
- `last`
- `mid_price`
- `spread`

新增但不破坏旧消费：

- quality / fallback side fields

所以 Stage 1 的策略是：

- 不直接删除 `bid/ask/last`
- 但显式告诉下游这些数是否是真 live

## 验证命令

```bash
pytest -q tests/unit/test_m0_contract.py
pytest -q tests/unit/test_structured_logging.py tests/replay/test_acceptance_replays.py
pytest -q
```

## 测试结果

- M0 quote transparency focused tests
  - pass
- replay / structured logging tests
  - pass
- full suite
  - `111 passed`

## 风险

- 当前 fallback 仍允许通过结构化标识继续流向下游；Stage 1 只做 transparency，不做更激进的 quote admissibility policy。
- live adapter 仍可能用 partial live quote / historical close 生成可运行 snapshot；真正是否允许推进，仍由下游 gate/admission 决定。

## Rollback

推荐回滚方式：

- revert Stage 1 quote transparency commit

本地回滚文件：

- [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py)
- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py)
- [test_m0_contract.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_m0_contract.py)

rollback verification:

- 如果这些字段回退，quote fallback 会重新退回到 notes-only 模式
- 不会单独破坏 M1-M6 基础运行，但会丢失 Stage 1 审计目标

