# Short EUR System


This system is not a trading system, it only has a a UI dashboard and shows the graph of eur/usd. The data source is through local LSEG api.

欧盟因格林兰岛事件抛售美元，当前欧洲内部的美元流动性无法维持当前的经济体+政党换人+美元回购 -> 欧元贬值
面向 `regime-aware short EUR/USD thesis / event-driven execution` 的 PFTM 工作流实现。

## 当前版本

当前仓库已经落地到 `v1.5` 主链路：

- `M0 Data Adapter Layer`
- `M1 Driver Pack`
- `M1.5 Regime Layer`
- `M2 Episode State Machine`
- `M3 Mispricing & Watchlist Engine`
- `M4 Research Risk Template`
- `M5 Final Gatekeeping Engine`
- `M6 Execution Risk Ticket`

系统保持以下边界不变：

- 单一策略：`Short EUR`
- 单一研究对象：`EUR/USD spot`
- 单一执行对象：`EUR futures front contract`
- 双数据层：`LSEG Workspace API（延迟）` + `IBKR（实时）`
- 双审批点：`Gate Approval` + `Ticket Approval`
- 不自动下单

## 核心升级

`v1.5` 的核心变化是把旧的单层 thesis 拆成：

- `RegimeDecision`
- `EpisodeSnapshot`

也就是：

- 上层判断中期 short EUR 宏观环境是否仍有效
- 中层判断当前是否出现新的可交易 episode
- 下层继续由 mispricing / gate / ticket 完成 timing 和出票

## 快速运行

默认模式现在是 `live`，会直接从 `LSEG + IBKR` 自动接数：

```bash
export ECB_OIS_3M_RIC='ESTR3MAVG='
export FED_OIS_3M_RIC='SOFR3MAVG='
export ECB_OIS_1Y_RIC='ESTR1YAVG='
export FED_OIS_1Y_RIC='.SR1Y'
export EURUSD_IV_RIC='EUR3MO='
python3 -m short_eur_system --gate-action approve --ticket-action approve
```

其中 `.SR1Y` 当前作为 1Y USD SOFR 的 provisional live mapping 使用。

如果 `LSEG` 事件桥接临时缺口需要人工补位，live 模式唯一允许的例外输入是结构化 `Event Override` 对象：

```bash
python3 -m short_eur_system --event-override examples/event_override.json --gate-action approve
```

`Event Override` 只能补 `event_name / event_time_utc / hours_to_event / event_bias`，不能补 `spot / OIS / yields / vol / bid / ask / last`，并且会进入 `override_log` 且受 `expires_at` TTL 约束。

`fair_value_estimate` 当前仍是研究层人工输入，默认值固定在配置里为 `0.95`，不会从 `LSEG / IBKR` 自动抓取，也不走 `Event Override`。

`EUR/USD implied vol` 在 `live` 模式下现在是必需字段，必须通过已配置的 `EURUSD_IV_RIC` 成功抓取；缺失或抓取失败会在 `M0` 阻断，而不是继续走降级路径。

如果只想跑 fixture / replay，必须显式声明 `--mode replay`：

```bash
python3 -m short_eur_system --mode replay --input examples/sample_payload.json --gate-action approve --ticket-action approve
```

输出为完整 JSON，包括：

- `regime_decision`
- `episode_snapshot`
- `watchlist_item`
- `gatekeeping_decision`
- `execution_risk_ticket`
- `audit_trail`
- `stage_snapshots`

另外，仓库现在也提供了可选的飞书摘要生成层：

- `build_run_summary`
- `build_run_bundle`
- `build_feishu_text_message`

## 运行测试

```bash
pytest -q
```

## 文档

- 冻结文档入口见 [docs/README.md](/Users/chenhaowang/Desktop/futsthuil/docs/README.md)
- 结构化日志见 [structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/structured_logging.py)
- 设计概览见 [architecture.md](/Users/chenhaowang/Desktop/futsthuil/docs/architecture.md)
