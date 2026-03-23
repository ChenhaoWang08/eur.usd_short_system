# Quote Fallback Readout

## 目标问题

回答以下 2 个问题：

4. `bid/ask/last` 缺失后为什么仍填入 `bar close`？
5. 下游如何知道 execution quote 是 fallback 而不是真实 live quote？

## 代码路径

- quote fetch and fallback:
  - [ibkr_tws.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/adapters/ibkr_tws.py#L151)
- M0 basis uses execution mid:
  - [m0_data_adapter.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m0_data_adapter.py#L89)
- M5 uses execution last / spread / bar state:
  - [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py#L79)
- M6 uses execution bid / ask / last directly:
  - [m6_execution_risk_ticket.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m6_execution_risk_ticket.py#L304)

## 当前规则说明

### Q4. `bid/ask/last` 缺失后为什么仍填入 `bar close`？

当前 IBKR adapter 的规则是：

- 如果 `bid/ask/last` 全缺：
  - `last = latest_bar.close`
  - `bid = latest_bar.close`
  - `ask = latest_bar.close`
- 如果只缺一部分：
  - 用 `last` 或另一侧报价补齐
- 如果 `last` 缺失但 `bid/ask` 都有：
  - `last = (bid + ask) / 2`

因此当前实现的目的不是暴露 quote 质量，而是尽量构造一个“看起来完整”的 `IBKRExecutionSnapshot`。

### Q5. 下游如何知道 execution quote 是 fallback 而不是真实 live quote？

当前下游并没有结构化字段可以直接判断。

唯一线索主要在：

- `execution_snapshot.notes`
- `execution_snapshot.fetch_log.missing_fields`

当前缺失的是：

- 没有 `live_quote_available`
- 没有 `bid_ask_snapshot_available`
- 没有 `quote_reference_type`
- 没有 `quote_quality_status`
- 没有 `fallback_applied`
- 没有 `fallback_reason`

所以答案是：

- 下游只能靠 `notes` 和 `fetch_log` 猜
- 不能靠一个稳定的 top-level structured contract 直接判断

## 运行证据

来自 frozen baseline `artifacts/stage1/final1_5_live_baseline_last_success.json`：

- `execution_snapshot.fetch_log.missing_fields = [ask, bid, last]`
- `execution_snapshot.notes` 明写：
  - `IBKR quote feed did not provide a usable bid/ask snapshot in time; execution prices fell back to the latest historical bar close.`
- 但最终 snapshot 仍然给出：
  - `bid = 1.15015`
  - `ask = 1.15015`
  - `last = 1.15015`
  - `bar_close = 1.15015`

这说明：

- fallback 值已经伪装成了正常 quote 字段
- 没有单独的结构化质量位

## 下游影响范围

- M0:
  - `signal_exec_basis` 通过 `execution_snapshot.mid_price` 计算
- M5:
  - `execution_spread`
  - `trend_support_state`
  - `price_action_signal`
- M6:
  - `entry_zone_final`
  - `hard_stop_final`
  - admission preconditions

也就是说，fallback quote 当前不是局部问题，而是 execution side 的上游污染点。

## 明确缺口

1. fallback 状态只能从 `notes` 识别
2. `bid/ask/last` 被补齐后会伪装成正常 live quote
3. 下游 contract 无法知道 execution price reference 的质量
4. `returned_fields` 仍把 `bid/ask/last` 记成返回成功，语义不够透明

## 结论

- `bid/ask/last` 之所以还能有值，是因为 adapter 主动用 `bar close` 或其它 quote 进行补齐
- 当前下游无法通过结构化字段知道它是 fallback，只能从 `notes / fetch_log.missing_fields` 间接识别

## 风险

- M5/M6 会把 fallback quote 当成正常 live quote 使用
- `execution_spread = 0.00000` 这类结果可能只是 fallback 产物，不是真实盘口质量

## Rollback

- 本 readout 只记录现状，无代码变更
- rollback verification:
  - `No rollback needed`

