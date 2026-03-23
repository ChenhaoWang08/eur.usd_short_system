# V1.5 Acceptance Readout

Status: `acceptance-owner-readout-from-observed-runtime`

## Evidence Base

- Requested runtime source:
  - `Final1.5.pdf`
  - Status: `not found in repo at audit time`
- Documentation proxy used for acceptance reconciliation only:
  - observed replay/stage snapshot output from `examples/sample_payload.json`
- Frozen acceptance baseline:
  - [SPEC_BASELINE_V1.md](/Users/chenhaowang/Desktop/futsthuil/docs/SPEC_BASELINE_V1.md)
  - [ACCEPTANCE_TESTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/ACCEPTANCE_TESTS.md)

## Readout Rule

- `已通过`
  - the observed runtime artifact directly shows the frozen requirement and the result is internally consistent
- `部分通过`
  - the observed runtime artifact shows the owner/surface, but does not fully exercise the whole acceptance envelope
- `未通过`
  - the observed runtime artifact contradicts the frozen requirement
- `无法判断`
  - the observed runtime artifact does not reach that layer or does not contain the needed evidence

## M0 Live-Admission Override

- For v1.5 execution-path acceptance, `M0` passes only when:
  - workspace `IBKR` live data exists and is verifiable
  - workspace `LSEG` live data exists and is verifiable
- If either source is missing:
  - `M0 = 未通过`
  - `error_message = "没有live数据"`
  - the program stops before `M1`
  - historical fallback is not allowed
  - replay/sample fallback is not allowed
- The replay-derived artifact used in this document is therefore not by itself a valid `M0` execution-path pass artifact.

## Acceptance Owner Readout

| Owner / Layer | Observed runtime evidence | Readout | Why |
|---|---|---|---|
| M0 | execution-path pass now requires verified workspace `IBKR + LSEG` live data; replay-derived artifact does not satisfy that requirement | `未通过` | v1.5 M0 acceptance now hard-requires both live sources; if either is missing or only replay/historical data exists, the program must stop before `M1` with `没有live数据` |
| M1 | `evidence_contract` present; `layer_role=driver_evidence_layer` | `已通过` | the observed run directly shows M1 as evidence-only owner |
| M1.5 | `decision_contract` present; `regime_state=short_eur_favorable`; no ambiguity/insufficiency/conflict | `已通过` | the observed run directly shows formal regime ownership and clean decision trace |
| M2 | `episode_snapshot` present; `episode_state=MISPRICING_WINDOW`; `transition_legal=true`; `ticketable_state=true` | `已通过` | the observed run directly shows canonical runtime state ownership |
| M3 | `tactical_fair_value_proxy` present; `fallback_triggered=false`; `valuation_mode=tactical_proxy_from_research_snapshot` | `已通过` | the observed run directly shows canonical valuation path |
| M4 | `execution_reference_zone` present; `availability_status=derived`; `legacy_mapping_applied=true` | `部分通过` | canonical zone exists, but the observed run still visibly depends on legacy compatibility mapping |
| M5 | `decision_contract` present; `final_gate=amber`; `downgrade_reasons=[event_near]`; no blocker | `已通过` | the observed run directly shows blocker/downgrade separation and non-red progression |
| M6 | `execution_risk_ticket=null`; no `M6 Execution Risk Ticket` stage in this run | `无法判断` | the observed artifact stops before M6, so there is no final-ticket runtime evidence |
| Workflow | `workflow_contract` present; `current_state=waiting_gate_approval`; legal next actions are gate-only | `部分通过` | waiting-gate legality is directly evidenced, but this run does not exercise ticket waiting, ready, or rejected outcomes |

## Required Distinction: M0-M5 vs M6

### M0-M5

- M0-M5 all have direct runtime evidence in the observed artifact.
- Their canonical surfaces are visible in either the main output or stage snapshots:
  - `m0_contract`
  - `evidence_contract`
  - `decision_contract`
  - `episode_snapshot`
  - `tactical_fair_value_proxy`
  - `execution_reference_zone`
  - `gatekeeping_decision.decision_contract`
- However, for execution-path acceptance the M0 rule above overrides all downstream interpretation:
  - if workspace live `IBKR` or `LSEG` is missing, the correct readout is still `M0 = 未通过`
  - the program must stop before `M1`
  - replay/historical/sample payload do not rescue M0 admission

### M6

- This observed artifact does **not** contain final-ticket runtime evidence.
- Specifically:
  - `execution_risk_ticket = null`
  - there is no `M6 Execution Risk Ticket` stage snapshot in the observed run
- So the correct owner readout is:
  - `M6 尚无 final ticket evidence`
  - not `M6 failed`
  - not `M6 completed`

## Observed Workflow Meaning

From the observed artifact:

- `current_state = waiting_gate_approval`
- `next_legal_actions = [gate_approve, gate_downgrade, gate_reject]`
- `ticket_approval = null`
- `execution_risk_ticket = null`

Acceptance-owner interpretation:

- the system has completed the research/gate-prep chain
- the system has **not** entered ticket approval
- the current human boundary is still `Gate Approval`

## Failure-Path Acceptance

### 1. Workspace has `IBKR + LSEG`

- `M0 = 已通过`
- both live sources are verifiable
- program may enter `M1`

### 2. Workspace is missing `IBKR`

- `M0 = 未通过`
- `error_message = "没有live数据"`
- program stops before `M1`

### 3. Workspace is missing `LSEG`

- `M0 = 未通过`
- `error_message = "没有live数据"`
- program stops before `M1`

### 4. Workspace is missing both `IBKR` and `LSEG`

- `M0 = 未通过`
- `error_message = "没有live数据"`
- program stops before `M1`

### 5. Historical/replay data exists but live data does not

- `M0 = 未通过`
- `error_message = "没有live数据"`
- program stops before `M1`
- historical fallback is not allowed
- replay/sample fallback is not allowed

## Canonical vs Compatibility Readout

### Healthy canonical evidence

- M0 canonical market context boundary is explicit
- M1 evidence layer is explicit
- M1.5 regime owner is explicit
- M2 runtime state owner is explicit
- M3 canonical tactical valuation path is active
- M5 blocker/downgrade owner is explicit
- workflow legality owner is explicit

### Compatibility still visibly active

- M4 still shows `legacy_mapping_applied = true`
- `research_entry_zone` is still present alongside `execution_reference_zone`
- compatibility naming remains visible in the broader runtime model, especially around `Thesis*` alias surfaces and retained legacy helpers

## Acceptance Conclusion

- For this specific observed run, the acceptance owner can say:
  - `M0-M5 have documentation-level runtime evidence in the replay-derived artifact`
  - `workflow gate-waiting boundary has runtime evidence`
  - `M6 final ticket does not yet have runtime evidence in this sample`
- Therefore the correct top-level readout is:
  - `the replay-derived artifact can still evidence downstream contract surfaces, but it does not satisfy the hardened M0 live-admission pass condition`
  - `v1.5 is not evidenced through final-ticket completion in this specific run`
