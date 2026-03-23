# Stage 2 Mispricing Layer Readout

## Replay Evidence

- [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)

当前样例输出：

- `fair_value_estimate = 1.06725`
- `fair_value_band_low = 1.0633240074259587`
- `fair_value_band_high = 1.0711759925740414`
- `mispricing_gap = 0.01475000000000004`
- `mispricing_zscore = 3.7570116911393656`
- `mispricing_state = rich_large`
- `model_confidence = 0.90`

## Interpretation

因为 `spot = 1.0820` 显著高于 `fair_value = 1.06725`，且偏离超过 `large` 阈值：

- `mispricing_state = rich_large`

这让 M3 不再需要依赖 narrative 才能表达“欧元偏贵”。

## Fallback Evidence

- [rrfv_fallback_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/rrfv_fallback_output.json)

fallback case 中：

- `fallback_applied = true`
- `availability_status = fallback`
- `model_confidence = 0.45`

说明 fallback path 已被结构化暴露，不再隐藏在 notes 里。
