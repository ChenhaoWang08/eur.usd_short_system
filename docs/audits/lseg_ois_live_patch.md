# LSEG OIS Live Patch Audit

## 1. current behavior

在修复前，live 路径会在 `LsegWorkspaceAdapter._fetch_ois_changes()` 中直接因为默认 `RIC=None` 抛出裸 `ValueError`，导致研究层在进入 `IBKR` 前就硬退出。

## 2. root cause / code path

- 根因 1：4 个 OIS live RIC 没有成为正式配置项
- 根因 2：缺失配置被当成普通运行时异常，而不是结构化 blocking 错误
- 根因 3：虽然当前实现已经是“取 level/history 后在代码中计算 change_bp”，但缺少 discovery 和错误语义

当前对 `M1/M2` 的审计结论：

- `ecb_ois_3m_change_bp`
- `fed_ois_3m_change_bp`
- `ecb_ois_1y_change_bp`
- `fed_ois_1y_change_bp`

这 4 个字段当前是 truly blocking。`M1` 会直接用它们计算 `eur_ois_slope / usd_ois_slope / ois_slope_diff`，`M2` 又会继续用前端政策驱动结果推 episode state，所以当前策略下不适合 degraded 继续放行。

## 3. proposed minimal patch

- 把 4 个 OIS RIC 变成正式 live 配置项，支持 env / CLI 注入
- live 缺失配置时改为抛 `WorkflowRuntimeError`
- 在 CLI 顶层把 runtime error 渲染成结构化 JSON 错误日志，而不是裸 traceback
- 保持“取 history/level，再在代码里计算 change_bp”的实现路径
- 新增 discovery 工具 `python3 -m short_eur_system.tools.discover_ois_rics`
- replay / fixture 路径不变，不伪装成 live

## 4. files changed

- `short_eur_system/__main__.py`
- `short_eur_system/adapters/lseg_workspace.py`
- `short_eur_system/runtime_errors.py`
- `short_eur_system/tools/discover_ois_rics.py`
- `tests/unit/test_lseg_adapter.py`
- `tests/unit/test_discover_ois_rics.py`

## 5. tests added / updated

- live + all OIS RIC configured
- live + one OIS RIC missing
- live + all OIS RIC missing
- discovery returns candidate list
- discovery returns empty-but-valid result when source unavailable
- replay fixture regression remains covered by existing replay tests

## 6. reproduction commands

当前最小复现：

```bash
cd /Users/chenhaowang/Desktop/futsthuil
export LSEG_APP_KEY='your_key'
python3 -m short_eur_system --mode live --gate-action approve --ticket-action approve
```

修复后验证：

```bash
cd /Users/chenhaowang/Desktop/futsthuil
export LSEG_APP_KEY='your_key'
export ECB_OIS_3M_RIC='ESTR3MAVG='
export FED_OIS_3M_RIC='SOFR3MAVG='
export ECB_OIS_1Y_RIC='ESTR1YAVG='
export FED_OIS_1Y_RIC='.SR1Y'
python3 -m short_eur_system --mode live --gate-action approve --ticket-action approve
python3 -m short_eur_system.tools.discover_ois_rics
pytest -q
```

## 7. rollback notes

- 回滚方式：撤销本次对 live OIS 配置、runtime error、discovery 工具和测试的改动
- 回滚后行为：live 路径会恢复成“默认 `RIC=None` 时抛裸 `ValueError`”
- replay / fixture：回滚前后都仍可用

## 8. residual risks

- discovery 目前依赖本地 `lseg.data` SDK 是否暴露可用的 search API；若 SDK 不支持，会返回 empty-but-valid 结果，不会瞎猜生产 RIC
- 即使配置了 RIC，账号权限不足或历史数据不足仍会触发 blocking 错误
- 当前只修复 OIS RIC 缺失问题，没有扩展到 fair value / event bridge / 其他 live mapping
