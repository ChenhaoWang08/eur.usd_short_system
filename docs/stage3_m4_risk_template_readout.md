# Stage 3 M4 Risk Template Readout

## Positive Case

证据：

- [post_stage3_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_replay_output.json)

当前正例：

- `template_quality_state = complete`
- `entry_reference_zone = {low: 1.076838, high: 1.0822}`
- `target_reference = 1.06725`
- `expected_reversion_path = spot_to_fair_value_lower`
- `risk_reward_estimate = 1.8785058455696708`

## Missing Zone Case

证据：

- [stage3_missing_zone_snapshot.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/stage3_missing_zone_snapshot.json)

当前缺 zone case：

- `template_quality_state = missing_dependency`
- `template_missing_fields = ["execution_reference_zone_missing"]`

这次不再只停留在 `research_zone_missing` narrative。
