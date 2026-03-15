# Docs Index

本目录用于冻结 Short EUR 系统的工程边界。

## 文档状态

- [PROJECT_BRIEF.md](/Users/chenhaowang/Desktop/futsthuil/docs/PROJECT_BRIEF.md)
  - 状态：ready
  - 用途：定义系统目标、范围、数据层与审批点
- [ENGINEERING_PLAYBOOK.md](/Users/chenhaowang/Desktop/futsthuil/docs/ENGINEERING_PLAYBOOK.md)
  - 状态：ready
  - 用途：定义 phase 顺序、PR 纪律、自检、日志、回滚与 Codex 工作规则
- [SSOT_v1.md](/Users/chenhaowang/Desktop/futsthuil/docs/SSOT_v1.md)
  - 状态：blocked_pending_authoritative_text
  - 用途：未来作为最高优先级行为基准
- [INTERFACE_CONTRACTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/INTERFACE_CONTRACTS.md)
  - 状态：partial_contract_freeze_in_progress
  - 用途：冻结通用对象与 `SignalSnapshot / ExecutionSnapshot / DriverPack / ThesisState`
- [ACCEPTANCE_TESTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/ACCEPTANCE_TESTS.md)
  - 状态：partial_acceptance_freeze_in_progress
  - 用途：定义模块级、链路级与 replay 样例验收口径

## 当前工程状态

- 已完成：repo skeleton、config template、logging skeleton、test runner skeleton
- 已存在：探索版 `M0-M6` 工作流实现
- 未完成：SSOT 正文、4.5+ 契约对象、完整 acceptance 样例全集

## 下一步约束

- 继续进入 `Phase 1` 前，应先补全并签字 `SSOT_v1` 与 `INTERFACE_CONTRACTS`
- 若未来代码行为与这些文档冲突，以 `SSOT_v1` 为准
