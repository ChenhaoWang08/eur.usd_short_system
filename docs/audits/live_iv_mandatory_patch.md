# Live IV Mandatory Patch Audit

## 1. current behavior

修复前，live 模式允许 `eurusd_implied_vol_pct = null` 继续进入正常研究链路。`LSEG` adapter 会把 IV 缺失记到 notes/missing_fields，但不会阻断，后续 `M1/M3/M4` 仍会把 IV 缺失当作可降级处理。

## 2. root cause / code path

- `LsegWorkspaceAdapter` 过去把 `eurusd_iv_ric` 视为可选配置
- `M1` 对缺失 IV 仍给出 `volatility_complacency_driver = 0.5`
- `M3` 把缺失 IV 视为 `IVState.NEUTRAL`
- `M4` 会因为缺失 IV 生成 low-confidence draft

这与新的 live 边界冲突，因为现在 live 模式下 IV 已是 required research-layer field。

## 3. proposed minimal patch

- 文档先更新：`PROJECT_BRIEF / INTERFACE_CONTRACTS / ACCEPTANCE_TESTS / README`
- live 配置新增正式 `EURUSD_IV_RIC`
- `LSEG` live adapter 改成 required IV fetch：
  - 缺配置 -> `LSEG_IV_RIC_MISSING`
  - fetch 失败 -> `LSEG_IV_FETCH_FAILED`
  - 返回空值 -> `LSEG_IV_REQUIRED_MISSING`
- `M0` 增加 live-required defensive check：`M0_REQUIRED_SIGNAL_FIELD_MISSING`
- `M1/M3/M4` 不再把 live 缺失 IV 当成正常 degraded 路径
- replay 缺失 IV 继续允许，仅用于回归与 fixture

## 4. files changed

- `docs/PROJECT_BRIEF.md`
- `docs/INTERFACE_CONTRACTS.md`
- `docs/ACCEPTANCE_TESTS.md`
- `README.md`
- `short_eur_system/__main__.py`
- `short_eur_system/adapters/lseg_workspace.py`
- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/m1_event_driver.py`
- `short_eur_system/m3_mispricing_watchlist.py`
- `short_eur_system/m4_research_risk_template.py`
- `short_eur_system/contracts/phase1.py`
- `tests/unit/test_interface_contracts.py`
- `tests/unit/test_lseg_adapter.py`
- `tests/integration/test_workflow.py`

## 5. tests added / updated

- live + IV configured + fetch success
- live + IV RIC missing
- live + IV fetch failed
- contract-level live snapshot requires IV
- replay + missing IV regression still works

## 6. reproduction commands

修复前典型问题复现：

```bash
cd /Users/chenhaowang/Desktop/futsthuil
export LSEG_APP_KEY='your_key'
python3 -m short_eur_system --mode live --gate-action approve --ticket-action approve
```

修复后正常验证：

```bash
cd /Users/chenhaowang/Desktop/futsthuil
export LSEG_APP_KEY='your_key'
export EURUSD_IV_RIC='EUR3MO='
export ECB_OIS_3M_RIC='ESTR3MAVG='
export FED_OIS_3M_RIC='SOFR3MAVG='
export ECB_OIS_1Y_RIC='ESTR1YAVG='
export FED_OIS_1Y_RIC='.SR1Y'
python3 -m short_eur_system --mode live --gate-action approve --ticket-action approve
pytest -q
```

## 7. rollback notes

- 回滚方式：撤销本次关于 live IV required 的文档、adapter、M0/M1/M3/M4 防御逻辑和测试改动
- 回滚后行为：live 缺失 IV 会重新回到“允许降级继续”的旧路径
- replay / fixture：回滚前后都可用

## 8. residual risks

- 当前 live 阻断依赖 `EURUSD_IV_RIC` 被正确配置并且账号可访问
- 若有人绕过 CLI 直接伪造 live snapshot，`M0/M1/M3/M4` 现在会防御性阻断
- 本次没有扩展到新的 IV discovery 工具；只把 live IV 从 optional 改成 required
