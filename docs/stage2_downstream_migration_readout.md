# Stage 2 Downstream Migration Readout

## Code Paths

- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)

## Before / After

before evidence:

- [post_stage1_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage1/post_stage1_replay_output.json)

after evidence:

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

关键变化：

- M3
  - before: `valuation_mode = tactical_proxy_from_research_snapshot`
  - after: `valuation_mode = rates_relative_mainline`
  - before proxy: `1.0685`
  - after proxy: `1.06725`

- M4
  - before `research_soft_target = 1.068259025990855`
  - after `research_soft_target = 1.06725`
  - now primary source is `valuation_output.fair_value_estimate`

- M5
  - before informational annotations 没有独立 valuation 可见性
  - after 新增：
    - `valuation_state=rich_large`
    - `valuation_model_version=rrfv.mvp.v1`
    - `valuation_significance_high`

## Validation

```bash
pytest -q tests/unit/test_m3_tactical_fair_value_proxy.py \
  tests/unit/test_m4_execution_reference_zone.py \
  tests/unit/test_m5_blocker_downgrade_contract.py
```

结果：

- `15 passed`

## Residual Risk

M4 仍保留 `legacy_watchlist_zone_mapped` 派生模式；这说明 Stage 2 已替换估值主链，但还没有重做 Stage 3 的 risk-template 主体。
