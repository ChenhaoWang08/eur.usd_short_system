# Stage 3 Regression Readout

## Commands

聚焦回归：

```bash
pytest -q \
  tests/unit/test_m3_tactical_fair_value_proxy.py \
  tests/unit/test_m4_execution_reference_zone.py \
  tests/unit/test_m5_blocker_downgrade_contract.py \
  tests/unit/test_m6_admission_contract.py \
  tests/unit/test_stage3_decision_ticketability.py \
  tests/unit/test_v1_5_observability.py \
  tests/replay/test_acceptance_replays.py \
  tests/integration/test_workflow.py
```

结果：

- `45 passed`

全量回归：

```bash
pytest -q
```

结果：

- `115 passed`

## Verified

1. decision chain 已独立于 valuation chain
2. M3 输出完整 setup qualification contract
3. M4 输出 risk template contract，并能解释 missing dependency
4. M5 gate 可解释 setup/template context
5. M6 ticketability contract 可运行
6. workflow handoff 可追踪
7. rollback 可用

## Rollback

主要回滚范围：

- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [m6_execution_risk_ticket.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m6_execution_risk_ticket.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)
- Stage 3 tests/docs/artifacts

未提交时的本地回滚建议：

```bash
git restore short_eur_system/__init__.py short_eur_system/domain.py short_eur_system/engine.py short_eur_system/m3_mispricing_watchlist.py short_eur_system/m4_research_risk_template.py short_eur_system/m5_final_gatekeeping.py short_eur_system/m6_execution_risk_ticket.py tests/replay/test_acceptance_replays.py tests/unit/test_m4_execution_reference_zone.py tests/unit/test_m5_blocker_downgrade_contract.py tests/unit/test_m6_admission_contract.py tests/unit/test_v1_5_observability.py
rm tests/unit/test_stage3_decision_ticketability.py
rm -rf artifacts/stage3
rm docs/stage3_regime_valuation_interaction_spec.md docs/stage3_regime_valuation_interaction_readout.md docs/stage3_m3_setup_qualification_spec.md docs/stage3_m3_setup_qualification_readout.md docs/stage3_m4_risk_template_spec.md docs/stage3_m4_risk_template_readout.md docs/stage3_m5_gate_spec.md docs/stage3_m5_gate_readout.md docs/stage3_m6_ticketability_spec.md docs/stage3_m6_ticketability_readout.md docs/stage3_workflow_handoff_readout.md docs/stage3_regression_readout.md
```

## Known Risks

- M4 仍保留 `legacy_watchlist_zone_mapped`
- M6 仍保留 `admission_contract` compatibility layer
- workflow 没有扩展新状态机，Stage 3 只做 minimal handoff
