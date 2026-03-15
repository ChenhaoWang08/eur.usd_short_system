# INTERFACE_CONTRACTS — Short EUR 系统

Status: `partial_contract_freeze_in_progress`

## 1. 文档目的

本文件定义 **Short EUR 系统** 的模块输入输出契约（Interface Contracts）。

用途：

- 作为工程实现的字段级边界
- 作为 Codex 的实现约束
- 作为模块验收与集成测试的基准
- 防止不同模块对同一字段、同一对象、同一状态做出不一致解释

本文件只定义：

- 输入对象
- 输出对象
- 字段
- 类型
- 必填性
- 默认值
- 合法枚举
- 约束
- 阻断/降级条件

本文件不解释策略优劣，不替代 SSOT。

## 2. 全局约定

### 2.1 时间格式

- 所有时间戳统一使用 `ISO-8601 UTC`
- 示例：`2026-03-15T08:30:00Z`

### 2.2 缺失值

- 缺失值统一使用 `null`
- 不允许用空字符串表示缺失数值
- 不允许用 `0` 代替未知值

### 2.3 价格语义

- `EUR/USD` 价格统一解释为 **USD per EUR**
- `EUR futures` 为执行对象，必须通过显式映射连接到研究对象
- 不允许默认认为 `EUR/USD spot == EUR futures`

### 2.4 数据来源标签

允许值：

- `LSEG`
- `IBKR`
- `DERIVED`
- `MANUAL_OVERRIDE`

### 2.5 Freshness 标记

允许值：

- `fresh`
- `stale`
- `missing`
- `derived`

### 2.6 系统错误码

允许值至少包含：

- `STALE_SIGNAL_DATA`
- `MISSING_SIGNAL_DATA`
- `MISSING_REALTIME_DATA`
- `BASIS_UNAVAILABLE`
- `THESIS_EXPIRED`
- `INVALID_STATE_TRANSITION`
- `MISPRICING_UNAVAILABLE`
- `EVENT_TOO_CLOSE`
- `CONTRACT_TOO_CLOSE_TO_EXPIRY`
- `RISK_BUDGET_UNAVAILABLE`
- `GATE_RED_BLOCK`
- `TICKET_INVALID`

## 3. 通用对象

## 3.1 `DataProvenance`

### 作用

记录字段或对象的来源与时效性。

### Schema

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `source_tag` | enum | 是 | 无 | `LSEG / IBKR / DERIVED / MANUAL_OVERRIDE` |
| `timestamp` | datetime | 是 | 无 | 生成或获取时间 |
| `freshness_flag` | enum | 是 | 无 | `fresh / stale / missing / derived` |

### 约束

- 所有模块输出对象必须包含 provenance 或 error_state
- 由计算得到的对象，`source_tag` 应为 `DERIVED`

## 3.2 `ErrorState`

### 作用

定义模块输出是否阻断下游流程。

### Schema

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `error_code` | string | null | 是 | null | 错误码 |
| `error_message` | string | null | 是 | null | 可读说明 |
| `degraded_mode` | boolean | 是 | false | 是否处于降级模式 |
| `blocking` | boolean | 是 | false | 是否阻断下游 |

### 约束

- `blocking=true` 时，下游模块必须停止或显式降级
- `degraded_mode=true` 不等于 `blocking=true`

# 4. 核心输入输出对象

## 4.1 `SignalSnapshot`

### 作用

研究层标准化输入快照。

由 M0 输出，供 M1/M2/M3/M4 使用。

### Schema

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `signal_object` | string | 是 | `"EURUSD_spot"` | 固定研究对象 |
| `signal_spot_eurusd` | float | 是 | 无 | EUR/USD 研究参考价 |
| `eur_ois_3m` | float | null | 否 | null | 欧元区 3M OIS |
| `eur_ois_1y` | float | null | 否 | null | 欧元区 1Y OIS |
| `usd_ois_3m` | float | null | 否 | null | 美元 3M OIS |
| `usd_ois_1y` | float | null | 否 | null | 美元 1Y OIS |
| `eu_2y` | float | null | 否 | null | 欧元区 2Y 收益率 |
| `eu_10y` | float | null | 否 | null | 欧元区 10Y 收益率 |
| `us_2y` | float | null | 否 | null | 美国 2Y 收益率 |
| `us_10y` | float | null | 否 | null | 美国 10Y 收益率 |
| `eurusd_realized_vol` | float | null | 否 | null | 已实现波动率 |
| `eurusd_iv` | float | null | 否 | null | 隐含波动率 |
| `event_calendar` | object | null | 否 | null | 事件日历对象 |
| `provenance` | object | 是 | 无 | `DataProvenance` |
| `error_state` | object | 是 | 无 | `ErrorState` |

### 约束

- `signal_spot_eurusd` 缺失时，研究层整体不可用
- OIS 与曲线字段允许部分缺失，但不可全部缺失
- `signal_object` 必须固定，不允许自由填写

## 4.2 `ExecutionSnapshot`

### 作用

执行层标准化输入快照。

由 M0 输出，供 M5/M6 使用。

### Schema

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `execution_object` | string | 是 | `"EUR_futures_front"` | 固定执行对象 |
| `exec_symbol_front` | string | 是 | 无 | IBKR 前月合约标识 |
| `exec_bid` | float | null | 否 | null | 买价 |
| `exec_ask` | float | null | 否 | null | 卖价 |
| `exec_last` | float | null | 否 | null | 最新价 |
| `front_expiry` | date | null | 否 | null | 到期日 |
| `days_to_expiry` | integer | null | 否 | null | 距到期天数 |
| `signal_exec_basis` | float | null | 否 | null | 研究对象与执行对象映射差 |
| `basis_deviation_flag` | boolean | 是 | false | 映射异常标记 |
| `realtime_bars` | object | null | 否 | null | 实时或准实时 bars |
| `provenance` | object | 是 | 无 | `DataProvenance` |
| `error_state` | object | 是 | 无 | `ErrorState` |

### 约束

- M5/M6 运行时，`exec_symbol_front` 必须存在
- `exec_last` 缺失时，可观察，不可出票
- `days_to_expiry` 缺失时，不允许进入最终票据
- `execution_object` 必须固定，不允许自由填写

## 4.3 `DriverPack`

### 作用

M1 输出的事件驱动包。

服务 thesis 生成，不直接输出交易信号。

### Schema

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `eur_ois_slope` | float | null | 否 | null |
| `usd_ois_slope` | float | null | 否 | null |
| `ois_slope_diff` | float | null | 否 | null |
| `eu_us_2y_spread` | float | null | 否 | null |
| `eu_us_10y_spread` | float | null | 否 | null |
| `eu_curve_slope` | float | null | 否 | null |
| `us_curve_slope` | float | null | 否 | null |
| `curve_confirmation_flag` | boolean | 是 | false |
| `iv_complacency_flag` | boolean | 是 | false |
| `front_end_policy_driver` | float | null | 否 | null |
| `curve_confirmation_driver` | float | null | 否 | null |
| `long_end_relative_growth_driver` | float | null | 否 | null |
| `volatility_complacency_driver` | float | null | 否 | null |
| `driver_snapshot_summary` | string | 是 | 无 |
| `driver_strength_score` | float | null | 否 | null |
| `provenance` | object | 是 | 无 |
| `error_state` | object | 是 | 无 |

### 约束

- `driver_snapshot_summary` 必须始终输出，哪怕降级
- `driver_strength_score` 不能替代文字摘要
- `curve_confirmation_flag` 与 `iv_complacency_flag` 必须总是给出布尔值

## 4.4 `ThesisState`

### 作用

M2 输出的事件状态机对象。

### Schema

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `thesis_state` | enum | 是 | 无 |
| `thesis_status` | enum | 是 | 无 |
| `dominant_driver` | string | null | 否 | null |
| `dominant_driver_confidence` | float | null | 否 | null |
| `next_catalyst` | string | null | 否 | null |
| `thesis_version_id` | string | 是 | 无 |
| `thesis_expiry_hint` | datetime | 是 | 无 |
| `state_transition_reason` | string | 是 | 无 |
| `state_transition_log` | array | 是 | `[]` |
| `override_applied` | boolean | 是 | false |
| `provenance` | object | 是 | 无 |
| `error_state` | object | 是 | 无 |

### 当前已知约束

- `thesis_version_id`、`thesis_expiry_hint`、`state_transition_reason` 必须始终存在
- `override_applied=true` 时，必须同步生成结构化 `override_log`
- `state_transition_log` 不能为空值对象；若无历史，输出空数组

### 待补充

- `thesis_state` 的合法枚举列表
- `thesis_status` 的合法枚举列表
- 4.5 之后对象的正式字段定义
