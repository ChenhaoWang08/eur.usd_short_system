# Stage 2 Feature Engineering Readout

## Goal

证明 OIS / 2Y / 10Y 三因子链已经实现，且从 raw observables 到 `x1 / x2 / x3` 的映射可回放。

## Code Path

- [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
- [test_rates_relative_fair_value_engine.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_rates_relative_fair_value_engine.py)

## Current Rule

特征定义：

```text
x1 = (ecb_ois_1y_change_bp - ecb_ois_3m_change_bp)
   - (fed_ois_1y_change_bp - fed_ois_3m_change_bp)
x2 = eu_2y_yield_bp - us_2y_yield_bp
x3 = eu_10y_yield_bp - us_10y_yield_bp
```

## Evidence

回放样例：

- [positive_typical_mispricing.json](/Users/chenhaowang/Desktop/futsthuil/tests/replay/fixtures/positive_typical_mispricing.json)

输出证据：

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

当前样例的特征值：

- `x1 = -2.0`
- `x2 = -195.0`
- `x3 = -175.0`

## Validation

执行命令：

```bash
pytest -q tests/unit/test_rates_relative_fair_value_engine.py
```

结果：

- `3 passed`

## Gap Closed

Stage 2 之前：

- raw rates observables 只散落在 `research_snapshot`
- 没有独立 feature owner

Stage 2 之后：

- `feature_snapshot` 成为独立输出
- `x1 / x2 / x3` 可被 replay、日志、下游模块直接消费

## Known Risk

当前特征链只做单时点切面，不做更复杂的时序对齐；这是 MVP 边界，不是遗漏。
