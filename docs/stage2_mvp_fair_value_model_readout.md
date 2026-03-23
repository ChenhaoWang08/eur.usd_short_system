# Stage 2 MVP Fair Value Model Readout

## Goal

证明 fair value 已由算法生成，而不是默认来自 manual scalar。

## Code Path

- [rates_relative_fair_value.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/rates_relative_fair_value.py)
- [config.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/config.py)

## Replay Sample

证据：

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

当前样例：

- `x1 = -2.0`
- `x2 = -195.0`
- `x3 = -175.0`

模型分解：

- `intercept = 1.10000`
- `b1*x1 = 0.00030 * -2.0 = -0.00060`
- `b2*x2 = 0.00012 * -195.0 = -0.02340`
- `b3*x3 = 0.00005 * -175.0 = -0.00875`

合计：

- `fair_value_estimate = 1.06725`

## Why This Value

当前样例里，三个利率相关因子都在压低 EUR/USD fair value：

- 前端 OIS 曲线相对变化偏弱
- 2Y 利差明显不利于 EUR
- 10Y 利差同样不利于 EUR

因此 fair value 被压到 `1.06725`，低于 spot `1.0820`。

## Fallback Evidence

显式 fallback 输出证据：

- [rrfv_fallback_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/rrfv_fallback_output.json)

该证据中：

- `fallback_applied = true`
- `availability_status = fallback`
- `source_reference = research_snapshot.fair_value_estimate`

说明 manual scalar 仍保留，但只作为 fallback，不再是主输出。

## Validation

```bash
pytest -q tests/unit/test_rates_relative_fair_value_engine.py
```

结果：

- `3 passed`
