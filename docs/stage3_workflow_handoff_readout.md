# Stage 3 Workflow Handoff Readout

## Current Approval Entry

当前 approval 入口仍是：

- `waiting_gate_approval`

当 gate approve 且 M6 ticketability 成立后：

- `execution_risk_ticket.ticketability_contract.approval_handoff_state = waiting_ticket_approval`
- workflow state = `waiting_ticket_approval`

证据：

- [post_stage3_gate_approved_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_gate_approved_output.json)

## Minimal Reviewer Output

owner / reviewer 现在最少能看到：

- current gate state
- draftable / ticketable state
- structured `ticket_payload`
- workflow next legal actions

## Legal Next Actions

当前 handoff 后只允许：

- `ticket_approve`
- `ticket_reject`

compatibility 状态仍存在，但 canonical handoff 真相已在 `ticketability_contract`。
