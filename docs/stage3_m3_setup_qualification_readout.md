# Stage 3 M3 Setup Qualification Readout

## Before / After

before Stage 3:

- M3 主要表达 `watchlist_status`
- “为什么不能推进”多靠 `watchlist_off` 和 narrative

after Stage 3:

- M3 增加 `setup_contract`
- 可以显式区分 `watchlist / qualified / draftable / blocked`

证据：

- before: [post_stage2_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage2/post_stage2_replay_output.json)
- after: [post_stage3_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_replay_output.json)

当前正例：

- `setup_state = draftable`
- `setup_tier = half`
- `mispricing_significance = high`
- `regime_valuation_alignment_state = aligned`

Validation:

```bash
pytest -q tests/unit/test_stage3_decision_ticketability.py
```
