# Stage 3 M6 Ticketability Readout

## Positive Ticketable Case

证据：

- [post_stage3_gate_approved_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_gate_approved_output.json)

当前输出：

- `draftable_state = true`
- `ticketable_state = true`
- `draft_blockers = []`
- `ticket_blockers = []`
- `approval_handoff_state = waiting_ticket_approval`

payload 中已包含：

- `underlying = 6EM6`
- `direction = short_eur`
- `entry_reference_zone`
- `invalidation`
- `target`
- `validity_window`
- `provenance`

## Handoff Semantics

当前 Stage 3 不做 auto-execution。  
ticketability 成立后，只 handoff 到：

- `waiting_ticket_approval`
