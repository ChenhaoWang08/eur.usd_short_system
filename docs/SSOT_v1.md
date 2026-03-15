# SSOT v1

Status: `blocked_pending_authoritative_text`

## 说明

该文件应当成为 Short EUR 系统的最高优先级行为定义，但当前对话中尚未提供完整正文。

在正式 SSOT 文本补齐并签字前：

- 当前代码只能被视为 `provisional scaffold`
- 不应继续做会冻结字段语义的跨模块实现
- 需要契约裁决的问题应进入 `degraded_mode = "ssot_pending"`

## 当前已知且应视为冻结的边界

- 单一策略：`Short EUR`
- 单一研究对象：`EUR/USD spot + OIS + EU/US rates`
- 单一执行对象：`EUR futures front contract`
- 双数据层：`LSEG delayed research` 与 `IBKR realtime execution`
- 双审批点：`Gate Approval` 与 `Ticket Approval`
- 不自动下单
- 强制保留 `signal_object != execution_object` 的显式映射

## 待 SSOT 明确的内容

- thesis versioning 规则
- override 的允许范围与字段级约束
- 各模块降级语义与错误码
- 各模块输出字段的最终命名与含义
- acceptance fixture 的判定口径
