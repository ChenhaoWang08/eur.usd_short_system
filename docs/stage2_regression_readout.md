# Stage 2 Regression Readout

## Goal

验证 Stage 2 在不扩展 workflow / M6 语义的前提下，已经建立独立 valuation mainline，并保持最小可运行性。

## Commands

聚焦回归：

```bash
pytest -q \
  tests/unit/test_rates_relative_fair_value_engine.py \
  tests/unit/test_m3_tactical_fair_value_proxy.py \
  tests/unit/test_m4_execution_reference_zone.py \
  tests/unit/test_m5_blocker_downgrade_contract.py \
  tests/unit/test_m6_admission_contract.py \
  tests/unit/test_module_rule_tables.py \
  tests/unit/test_v1_5_observability.py \
  tests/replay/test_acceptance_replays.py \
  tests/integration/test_workflow.py
```

结果：

- `50 passed`

全量回归：

```bash
pytest -q
```

结果：

- `115 passed`

## Verified Outcomes

1. fair value 已独立于 M0  
   证据：`WorkflowResult.valuation_output` 与 `Stage 2 Valuation Mainline`

2. valuation output 可回放  
   证据：[post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

3. fair value 不再默认来自 manual input  
   证据：M3 canonical path `valuation_mode = rates_relative_mainline`

4. M3 不再默认使用 `legacy_manual_fallback`  
   证据：[test_m3_tactical_fair_value_proxy.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_m3_tactical_fair_value_proxy.py)

5. M4 / M5 已消费新 valuation output  
   证据：before/after 对比见 [stage2_downstream_migration_readout.md](/Users/chenhaowang/Desktop/futsthuil/docs/stage2_downstream_migration_readout.md)

6. mispricing gap / z-score / band 可解释  
   证据：见 [stage2_mispricing_layer_readout.md](/Users/chenhaowang/Desktop/futsthuil/docs/stage2_mispricing_layer_readout.md)

7. rollback 可用  
   见下文

## Rollback

代码回滚范围：

- [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
- [config.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/config.py)
- [domain.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/domain.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)
- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [__init__.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/__init__.py)
- [test_rates_relative_fair_value_engine.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_rates_relative_fair_value_engine.py)
- Stage 2 docs/artifacts

未提交时的最小回滚路径：

```bash
git restore short_eur_system/__init__.py short_eur_system/config.py short_eur_system/domain.py short_eur_system/engine.py short_eur_system/m3_mispricing_watchlist.py short_eur_system/m4_research_risk_template.py short_eur_system/m5_final_gatekeeping.py tests/replay/test_acceptance_replays.py tests/unit/test_m3_tactical_fair_value_proxy.py tests/unit/test_v1_5_observability.py
rm short_eur_system/rates_relative_fair_value.py tests/unit/test_rates_relative_fair_value_engine.py
rm -rf artifacts/stage2
rm docs/stage2_feature_engineering_spec.md docs/stage2_feature_engineering_readout.md docs/stage2_mvp_fair_value_model_spec.md docs/stage2_mvp_fair_value_model_readout.md docs/stage2_mispricing_layer_spec.md docs/stage2_mispricing_layer_readout.md docs/stage2_downstream_migration_plan.md docs/stage2_downstream_migration_readout.md docs/stage2_regression_readout.md
```

## Known Risks

- 系数仍是 governed static coefficients，不是历史回归估计
- M1.5 / M2 仍保留 legacy scalar fair value 读取
- M4 仍保留 legacy zone mapping，Stage 3 才会继续清理 decision chain 主体
