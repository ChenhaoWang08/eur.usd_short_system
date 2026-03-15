# Short EUR System

面向 **event-driven short EUR/USD thesis** 的首版 PFTM 工作流骨架。

当前仓库已经补齐 `Phase 0` 所需的文档与工程骨架：

- 冻结文档入口见 [docs/README.md](/Users/chenhaowang/Desktop/futsthuil/docs/README.md)
- 结构化日志 skeleton 见 [structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/structured_logging.py)
- 测试入口脚本见 [run_tests.sh](/Users/chenhaowang/Desktop/futsthuil/scripts/run_tests.sh)

在 `SSOT / INTERFACE_CONTRACTS / ACCEPTANCE_TESTS` 未由业务侧最终签字前，当前实现应视为 **provisional scaffold**，后续 `Phase 1+` 变更需要先对齐这些文档。

当前版本聚焦：

- 单一策略：`Short EUR`
- 单一研究对象：`EUR/USD spot`
- 单一执行对象：`EUR futures front contract`
- 双数据层：`LSEG Workspace API（延迟）` + `IBKR（实时）`
- 双审批点：`Gate Approval` + `Ticket Approval`

## 模块映射

- `M0 Data Adapter Layer`
- `M1 Event Driver Pack`
- `M2 Thesis State Machine`
- `M3 Mispricing & Watchlist Engine`
- `M4 Research Risk Template`
- `M5 Final Gatekeeping Engine`
- `M6 Execution Risk Ticket`

## 核心原则

- 显式区分 `signal_object = EUR/USD spot` 与 `execution_object = EUR futures front contract`
- 每个阶段产出可序列化快照，便于审计与回滚
- 不自动下单，只生成可审批的执行风险票据
- 默认自动跑到审批点，人工只保留两个正式裁决动作

## 快速运行

```bash
python3 -m short_eur_system --input examples/sample_payload.json --gate-action approve --ticket-action approve
```

输出为完整 JSON，包括：

- thesis 状态
- mispricing watchlist
- gatekeeping 结果
- execution risk ticket
- audit trail
- stage rollback snapshots

## 运行测试

```bash
pytest
```

## 当前假设

- `signal_exec_basis = futures_mid - spot`
- `basis_deviation_flag` 以固定阈值监控，而不是隐式假设现汇与期货可直接等价
- 首版使用内置阈值和样例数据，后续再把 `M0` 接到真实 LSEG / IBKR adapter

更多设计说明见 [docs/architecture.md](/Users/chenhaowang/Desktop/futsthuil/docs/architecture.md)。
