# V1.5 Runtime Architecture

Status: `runtime-backfill-from-observed-output`

## Evidence Base

- Requested runtime artifact:
  - `Final1.5.pdf`
  - Status: `not found in repo at audit time`
- Documentation evidence proxy used for this backfill only:
  - `./.venv-live/bin/python -m short_eur_system --mode replay --input examples/sample_payload.json`
  - observed `WorkflowResult` JSON
  - observed `stage_snapshots`
- Frozen baseline used for reconciliation:
  - [SPEC_BASELINE_V1.md](/Users/chenhaowang/Desktop/futsthuil/docs/SPEC_BASELINE_V1.md)
  - [INTERFACE_CONTRACTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/INTERFACE_CONTRACTS.md)
  - [ACCEPTANCE_TESTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/ACCEPTANCE_TESTS.md)

## Mapping Note

- Because `Final1.5.pdf` is absent from the repository, the documentation reconciliation below uses the observed replay/stage-snapshot output generated from `examples/sample_payload.json` as an audit proxy only.
- This document therefore reconciles:
  - `frozen v1 docs`
  - `observed v1.5 documentation proxy`
- That replay/sample artifact is not a legal execution-path substitute for workspace live data.
- It does not invent any new module or behavior beyond what the current runtime emitted, except where this document explicitly fixes the v1.5 M0 admission rule.

## Observed Runtime Chain

The observed documentation proxy materializes the following chain:

1. `M0 Data Adapter Layer`
2. `M1 Driver Pack`
3. `M1.5 Regime Layer`
4. `M2 Episode State Machine`
5. `M3 Mispricing & Watchlist Engine`
6. `M4 Research Risk Template`
7. `M5 Final Gatekeeping Engine`
8. `Workflow Approval Binding`

Observed stop point:

- `workflow_contract.current_state = waiting_gate_approval`
- `execution_risk_ticket = null`
- `ticket_approval = null`

So the observed run reaches a validated pre-M6 workflow boundary, but does not produce final-ticket runtime evidence.

## Runtime Responsibilities

### M0 Data Adapter Layer

- Runtime owner:
  - `CanonicalMarketContext`
- Runtime canonical surface:
  - `m0_contract`
- v1.5 execution-path rule:
  - `required_live_sources = [IBKR, LSEG]`
  - if workspace live data is unavailable from either source:
    - `admission_status = blocked`
    - `blocker_status = hard_fail`
    - `blocker_reason = no_live_data`
    - `error_message = "没有live数据"`
    - stop before `M1`
  - no historical, replay, or sample-payload substitute is permitted on the execution path
- Observed role in the documentation proxy:
  - normalize research + execution inputs
  - preserve `signal_object != execution_object`
  - expose freshness, blocker, and provenance at the context boundary
- Delta vs frozen v1 docs:
  - the frozen baseline described an auditable market context boundary, but the v1.5 spec now fixes that boundary as a workspace live-data admission gate through `m0_contract`
  - missing `IBKR` or `LSEG` live data is a hard stop and must not degrade to historical/replay/sample execution input

### M1 Driver Pack

- Runtime owner:
  - `EventDriverPack`
- Runtime canonical surface:
  - `evidence_contract`
- Observed role:
  - structure OIS / spread / curve / vol evidence
  - stop short of regime / episode / workflow ownership
- Delta vs frozen v1 docs:
  - frozen v1 already required driver evidence, but current runtime explicitly marks M1 as `driver_evidence_layer`
  - legacy conclusion-like helpers survive as compatibility only

### M1.5 Regime Layer

- Runtime owner:
  - `RegimeDecision`
- Runtime canonical surface:
  - `decision_contract`
- Observed role:
  - own the high-level regime conclusion
  - serialize confidence, evidence trace, and ambiguity/insufficiency/conflict flags
  - hand off to M2 without owning episode, ticketability, or workflow legality
- Delta vs frozen v1 docs:
  - frozen v1 docs described M1.5 as a formal regime layer
  - current runtime hardens that into an explicit decision contract and stage boundary
  - current observed run shows `regime_state = short_eur_favorable` with `ambiguity_flags = []`, `insufficiency_flags = []`, `conflict_flags = []`

### M2 Episode State Machine

- Runtime owner:
  - `EpisodeSnapshot`
- Runtime canonical surface:
  - `episode_snapshot`
- Observed role:
  - own runtime tradable-window state
  - emit legal transition result, inferred state, reseed metadata, downstream permission, and ticketability
- Delta vs frozen v1 docs:
  - frozen v1 docs described `EpisodeState`
  - current runtime emits `EpisodeSnapshot` as the actual contract owner and retains `ThesisState` only as alias/adapter
  - current observed run shows:
    - `episode_state = MISPRICING_WINDOW`
    - `transition_legal = true`
    - `ticketable_state = true`

### M3 Mispricing & Watchlist Engine

- Runtime owner:
  - `TacticalFairValueProxy`
- Runtime canonical surface:
  - `watchlist_item.tactical_fair_value_proxy`
- Observed role:
  - make valuation reference explicit
  - drive mispricing/watchlist semantics from the canonical tactical proxy
- Delta vs frozen v1 docs:
  - frozen v1 docs centered `fair_value_proxy`
  - current runtime still emits `fair_value_proxy`, but canonical ownership is now the structured tactical proxy
  - current observed run uses the canonical path with `fallback_triggered = false`

### M4 Research Risk Template

- Runtime owner:
  - `ExecutionReferenceZone`
- Runtime canonical surface:
  - `research_risk_template.execution_reference_zone`
- Observed role:
  - own execution-reference-zone semantics
  - map retained `research_entry_zone` as compatibility only
  - keep missingness distinct from policy/gate conclusions
- Delta vs frozen v1 docs:
  - frozen v1 docs described `research_entry_zone` as the visible draft output
  - current runtime keeps it, but only alongside the canonical `execution_reference_zone`
  - current observed run still shows `legacy_mapping_applied = true`

### M5 Final Gatekeeping Engine

- Runtime owner:
  - `GatekeepingDecision.decision_contract`
- Observed role:
  - own blocker vs downgrade vs informational timing semantics
  - stop before workflow approval legality
- Delta vs frozen v1 docs:
  - frozen v1 docs centered `overall_gate` and timing-only behavior
  - current runtime keeps that, but adds explicit blocker/downgrade separation and precedence trace

### M6 Execution Risk Ticket

- Runtime owner:
  - `ExecutionRiskTicket.admission_contract`
- Observed role in this run:
  - not reached
- Delta vs frozen v1 docs:
  - frozen v1 expected a final ticket stage
  - the observed run stops before M6 because workflow is still at `waiting_gate_approval`
  - therefore this architecture backfill cannot claim final-ticket runtime evidence from the observed artifact

### Workflow Approval Binding

- Runtime owner:
  - `WorkflowBindingContract`
- Runtime canonical surface:
  - `workflow_contract`
- Observed role:
  - own approval-state legality
  - bind legal actions to explicit workflow states
  - stop stray approval fields from acting like implicit workflow truth
- Observed state in this run:
  - `current_state = waiting_gate_approval`
  - `next_legal_actions = [gate_approve, gate_downgrade, gate_reject]`
- Delta vs frozen v1 docs:
  - frozen v1 docs clearly preserved two approval points, but did not surface workflow as a first-class runtime object as explicitly as current runtime does
  - current runtime now treats workflow as its own contract owner, not as loose metadata on M5/M6

## Responsibility Focus: M1.5 vs M2 vs Workflow

| Layer | Observed owner | What it owns | What it does not own |
|---|---|---|---|
| M1.5 | `RegimeDecision` | regime conclusion, confidence, decision trace | episode lifecycle, ticketability, approval legality |
| M2 | `EpisodeSnapshot` | tradable-window state, transition legality, reseed metadata, downstream permission | macro regime ownership, manual approvals |
| Workflow | `WorkflowBindingContract` | approval-state legality, legal actions, rejection transitions | M5 blocker policy, M6 admission policy, execution automation |

## Delta Reconciliation Summary

Compared with frozen v1 docs, the observed runtime is not a different product, but it is a more explicit one:

- `M1.5` is no longer merely “regime-like semantics”; it is an explicit contract owner
- `M2` is no longer effectively a thesis alias; `EpisodeSnapshot` is the runtime truth and `ThesisState` is compatibility only
- `Workflow Approval Binding` is no longer just the tail of M5/M6; it is a surfaced legality layer with explicit states/actions

## Limits of This Backfill

- No authoritative `Final1.5.pdf` was available for direct citation.
- No direct final-ticket runtime artifact was observed in this sample.
- The replay/sample artifact used above is documentation evidence only and must not be read as a legal execution-path input.
- For the execution path, `M0` now requires workspace live `IBKR + LSEG`; if either is missing, the program must stop before `M1` with `error_message = "没有live数据"`.
- Therefore this architecture backfill is authoritative for:
  - `M0-M5`
  - workflow gate-waiting state
- It is not authoritative for:
  - final M6 ticket payload from this specific observed run
