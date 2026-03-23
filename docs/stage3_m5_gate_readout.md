# Stage 3 M5 Gate Readout

## Positive Case

证据：

- [post_stage3_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_replay_output.json)

当前正例：

- `final_gate = amber`
- `final_tier = starter`
- `downgrade_reasons = ["event_near"]`
- `approval_recommendation = manual_review_starter`
- `gate_summary = Gate=amber; tier=starter; setup_state=draftable; template_quality=complete; downgrades=event_near.`

## Key Change

before Stage 3:

- M5 主要解释 trend/deviation/event/expiry

after Stage 3:

- M5 额外显式解释 setup state、template quality、valuation significance
