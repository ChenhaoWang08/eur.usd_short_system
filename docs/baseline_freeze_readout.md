# Baseline Freeze Readout

## 目标

冻结 Stage 1 的 authoritative runtime artifact，后续所有 M0 forensic readout 与 redesign spec 都只引用这一份 baseline，不再边查边换样本。

## Freeze Decision

- authoritative runtime artifact:
  - `artifacts/stage1/final1_5_live_baseline_last_success.json`
- freeze reason:
  - 这是当前工作区内最近一次成功完成的 live `WorkflowResult` JSON
  - 后续重新拉 live 时，IBKR 已出现拒连，说明运行环境在漂，必须先冻结这份成功样本

## 运行命令

成功样本对应命令：

```bash
./.venv-live/bin/python -m short_eur_system --mode live --lseg-app-key <redacted> --ibkr-port 7496 > /tmp/short_eur_live_latest.json
cp /tmp/short_eur_live_latest.json artifacts/stage1/final1_5_live_baseline_last_success.json
```

失败重取样命令：

```bash
./.venv-live/bin/python -m short_eur_system --mode live --lseg-app-key <redacted> --ibkr-port 7496 > artifacts/stage1/final1_5_live_baseline_<timestamp>.json
```

## 输入

- mode:
  - `live`
- research source:
  - `LSEG Workspace`
- execution source:
  - `IBKR TWS`
- input payload:
  - `none`
- event override:
  - `none`

## 输出 Artifact

- frozen artifact:
  - `artifacts/stage1/final1_5_live_baseline_last_success.json`
- artifact size:
  - `83859 bytes`
- source file at freeze time:
  - `/tmp/short_eur_live_latest.json`
- source mtime:
  - `2026-03-16T23:13:57+0800`
- frozen copy mtime:
  - `2026-03-17T07:40:24+0800`

## Git / Runtime Metadata

- git branch:
  - `main`
- git commit:
  - `fbedf35a657aae60e843d4527792bbc460f95b1e`
- freeze time UTC:
  - `2026-03-16T23:40:03Z`
- freeze time local:
  - `2026-03-17T07:40:03+0800`

## 运行成功证明

- top-level output keys:
  - `market_context`
  - `event_driver_pack`
  - `regime_decision`
  - `episode_snapshot`
  - `watchlist_item`
  - `research_risk_template`
  - `gatekeeping_decision`
  - `workflow_contract`
- stage snapshots present:
  - `M0 Data Adapter Layer`
  - `M1 Driver Pack`
  - `M1.5 Regime Layer`
  - `M2 Episode State Machine`
  - `M3 Mispricing & Watchlist Engine`
  - `M4 Research Risk Template`
  - `M5 Final Gatekeeping Engine`
  - `Workflow Approval Binding`
- output status:
  - `waiting_gate_approval`
- current problem markers in frozen artifact:
  - `front_contract = 6EH6`
  - `expiry = 2026-03-16`
  - `days_to_expiry = 0`
  - `m0_contract.admission_status = eligible`
  - `execution_snapshot.fetch_log.missing_fields = [ask, bid, last]`
  - `research_snapshot.event_name = Live market snapshot`
  - `research_snapshot.hours_to_event = 999`
  - `research_snapshot.fair_value_estimate = 0.95`

## Re-acquisition Failure After Freeze Decision

在 freeze 决策前，我尝试重新拉一份新的 live baseline，结果失败：

- failure time:
  - `2026-03-16T23:40:03Z`
- failure:
  - `ConnectionRefusedError: [Errno 61] Connection refused`
- current port check at that time:
  - `127.0.0.1:7496 = closed`
  - `127.0.0.1:7497 = closed`

结论：

- 运行环境已经不稳定
- freeze 后必须以 `artifacts/stage1/final1_5_live_baseline_last_success.json` 为唯一 baseline

## 风险

- frozen artifact 是最近一次成功 live 结果，但不是在 freeze 当秒重新生成的
- live 环境当前已漂移，后续如果继续直接拉新样本，证据会混入环境波动

## Rollback

- 如果 owner 不接受这份 baseline：
  - 删除 `artifacts/stage1/final1_5_live_baseline_last_success.json`
  - 重新在稳定 live 环境下生成并冻结新的 authoritative artifact
- rollback verification:
  - baseline 文件可独立删除，不影响代码运行路径

