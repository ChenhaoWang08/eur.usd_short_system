# Stage 3 M6 Ticketability Spec

## Goal

在不改 workflow legality owner 的前提下，把 M6 从 admission-only surface 扩展成最小 ticketability owner。

## Canonical Surface

- `execution_risk_ticket.ticketability_contract`

## Required Fields

- `draftable_state`
- `ticketable_state`
- `draft_blockers`
- `ticket_blockers`
- `ticket_payload`
- `approval_handoff_state`

## Payload Rule

最小 `ticket_payload` 包含：

- underlying / execution object
- direction
- entry reference zone
- invalidation
- target
- sizing placeholder / risk placeholder
- validity window
- provenance / evidence references
- current gate state

## Compatibility

`admission_contract` 保留，作为 upstream admission legality surface，不直接删除。
