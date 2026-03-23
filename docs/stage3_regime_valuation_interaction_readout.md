# Stage 3 Regime x Valuation Interaction Readout

## Positive Case

证据：

- [post_stage3_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_replay_output.json)

当前正例：

- `setup_regime_state = short_eur_favorable`
- `regime_valuation_alignment_state = aligned`
- `alignment_blocker = null`
- `alignment_downgrade = null`

原因：

- `mispricing_state = rich_large`
- regime 仍为 `short_eur_favorable`

## Neutral Case

证据：

- [stage3_neutral_setup_snapshot.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/stage3_neutral_setup_snapshot.json)

当前 neutral case：

- `regime_valuation_alignment_state = degraded`
- `alignment_downgrade = neutral_regime_caps_setup`
- `setup_state = watchlist`

说明 neutral 在当前实现里是 cap / weighting，而不是 veto。
