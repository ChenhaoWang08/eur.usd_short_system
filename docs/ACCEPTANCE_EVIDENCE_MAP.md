# ACCEPTANCE_EVIDENCE_MAP

Status: `current_version_acceptance_evidence_map`

## Purpose

- This file maps each module-level current-spec conclusion to available evidence. `[implementation_aligned_interpretation]`
- It is not limited to the frozen docs; it also records:
  - implementation observation evidence
  - runtime-output evidence
  - test evidence used to support current-state reconstruction `[implementation_aligned_interpretation]`

## Evidence Classes Used Here

- `Document Evidence`: frozen documents
- `Implementation Observation`: current code and current contracts
- `Runtime Evidence`: actual workflow output captured on `2026-03-16`
- `Test Evidence`: current tests proving behavior that was not directly captured in the sampled runtime outputs

## Runtime Captures Used

### Capture R1

- Command:

```bash
./.venv-live/bin/python -m short_eur_system --mode replay --input examples/sample_payload.json
```

- Observed status: `waiting_gate_approval` `[observed_in_runtime_output]`
- Main value:
  - confirms `M0 -> M5` full payload shape
  - confirms M6 does not exist before Gate Approval
  - confirms current stage snapshots up to M5 `[observed_in_runtime_output]`

### Capture R2

- Command:

```bash
./.venv-live/bin/python -m short_eur_system --mode replay --input examples/sample_payload.json --gate-action approve
```

- Observed status: `waiting_ticket_approval` `[observed_in_runtime_output]`
- Main value:
  - confirms M6 exists after Gate Approval
  - confirms ticket status can exist as `pending_approval`
  - confirms Gate Approval is a real workflow boundary `[observed_in_runtime_output]`

### Capture R3

- Command:

```bash
./.venv-live/bin/python -m short_eur_system --mode replay --input examples/sample_payload.json --gate-action approve --ticket-action approve
```

- Observed status: `ready_for_execution` `[observed_in_runtime_output]`
- Main value:
  - confirms end-to-end positive replay path
  - confirms final ticket structure and approval lifecycle `[observed_in_runtime_output]`

### Capture R4

- Command:

```bash
./.venv-live/bin/python -m short_eur_system --mode replay --input examples/sample_payload.json --gate-action reject
```

- Observed status: `rejected` `[observed_in_runtime_output]`
- Main value:
  - confirms Gate Approval rejection stops the chain before final execution readiness
  - confirms M6 is not required to exist for workflow rejection `[observed_in_runtime_output]`

---

## Module Evidence Map

| Module | Document Evidence | Implementation Observation | Runtime Evidence | Test Evidence | Current Confidence | Remaining Evidence Gap |
| --- | --- | --- | --- | --- | --- | --- |
| `M0 Data Adapter` | `PROJECT_BRIEF`, `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `architecture` `[documented]` | `m0_data_adapter.py`, `domain.py`, `lseg_workspace.py`, `runtime_errors.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` all show `market_context`, basis fields, runtime mode, and snapshot assembly. `[observed_in_runtime_output]` | `tests/unit/test_lseg_adapter.py`, `tests/unit/test_event_override.py`, `tests/unit/test_cli_modes.py` `[implementation_aligned_interpretation]` | High | direct live success / live blocker runtime samples are still missing from this evidence pack |
| `M1 Driver Pack` | `architecture`, `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `SSOT_v1` `[documented]` | `m1_event_driver.py`, `config.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` show full `event_driver_pack` positive path. `[observed_in_runtime_output]` | `tests/integration/test_workflow.py`, replay regression for missing IV, module rule tests `[implementation_aligned_interpretation]` | High for positive path, Medium for degraded path | direct runtime sample for replay missing-IV degraded path and live IV blocker not captured here |
| `M1.5 Regime Layer` | `PROJECT_BRIEF`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `architecture`, `SSOT_v1` `[documented]` | `m1_5_regime_layer.py`, `engine.py`, `config.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` all include explicit `M1.5 Regime Layer` stage and `regime_decision`. `[observed_in_runtime_output]` | `tests/unit/test_module_rule_tables.py`, `tests/integration/test_workflow.py` `[implementation_aligned_interpretation]` | High | disabled-regime fallback path lacks direct runtime evidence |
| `M2 State / Episode` | `PROJECT_BRIEF`, `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `SSOT_v1` `[documented]` | `m2_thesis_state_machine.py`, `domain.py`, CLI legacy-state parsing in `__main__.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` show `episode_snapshot` positive path and naming surface. `[observed_in_runtime_output]` | `tests/unit/test_module_rule_tables.py`, `tests/replay/test_acceptance_replays.py`, `tests/integration/test_workflow.py` `[implementation_aligned_interpretation]` | Medium-High | direct runtime evidence for exhaustion, invalidation, and reseed is missing in this pack |
| `M3 Mispricing & Watchlist` | `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `SSOT_v1` `[documented]` | `m3_mispricing_watchlist.py`, `domain.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` show positive watchlist outputs, helper states, and fair-value proxy. `[observed_in_runtime_output]` | `tests/unit/test_module_rule_tables.py`, replay reseed tests, integration workflow tests `[implementation_aligned_interpretation]` | Medium-High | direct runtime evidence for watchlist-off but regime-valid case, replay missing-IV neutral case, and reseed window reopening is missing here |
| `M4 Research Risk Template` | `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `architecture`, `SSOT_v1` `[documented]` | `m4_research_risk_template.py`, `domain.py` `[implementation_aligned_interpretation]` | `R1`, `R2`, `R3`, `R4` show positive valid draft output. `[observed_in_runtime_output]` | `tests/integration/test_workflow.py`, replay missing-IV regression case `[implementation_aligned_interpretation]` | Medium-High | live blocker runtime sample and invalid-draft runtime sample are missing |
| `M5 Final Gatekeeping` | `PROJECT_BRIEF`, `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `SSOT_v1` `[documented]` | `m5_final_gatekeeping.py`, `engine.py`, `domain.py` `[implementation_aligned_interpretation]` | `R1` proves stop at gate boundary; `R2` proves gate-approved path into M6; `R4` proves reject path. `[observed_in_runtime_output]` | `tests/replay/test_acceptance_replays.py`, `tests/unit/test_module_rule_tables.py`, `tests/integration/test_workflow.py` `[implementation_aligned_interpretation]` | High for approval boundary, Medium for full blocker matrix | runtime evidence for stale execution, wide spread, large deviation, and regime-neutral cap not directly captured |
| `M6 Execution Risk Ticket` | `INTERFACE_CONTRACTS`, `ACCEPTANCE_TESTS`, `ENGINEERING_PLAYBOOK`, `architecture`, `SSOT_v1` `[documented]` | `m6_execution_risk_ticket.py`, `engine.py`, `domain.py` `[implementation_aligned_interpretation]` | `R2` proves pending ticket before Ticket Approval; `R3` proves approved final ticket. `[observed_in_runtime_output]` | `tests/replay/test_acceptance_replays.py`, `tests/unit/test_module_rule_tables.py`, `tests/integration/test_workflow.py` `[implementation_aligned_interpretation]` | High for positive lifecycle, Medium for full admission matrix | runtime evidence for ticket rejection, roll-attention path, and `REPRICING_CONFIRMATION` ticket path is missing |

---

## Special Focus Evidence Map

### 1. Is `M1.5` Officially Present?

- Document evidence:
  - `PROJECT_BRIEF` module list includes `M1.5 Regime Layer`
  - `ACCEPTANCE_TESTS` has a dedicated M1.5 acceptance section
  - `ENGINEERING_PLAYBOOK` and `SSOT_v1` both define it explicitly `[documented]`
- Implementation observation:
  - `short_eur_system/m1_5_regime_layer.py`
  - `ShortEurWorkflowEngine` instantiates and runs it `[implementation_aligned_interpretation]`
- Runtime evidence:
  - `R1`, `R2`, `R3`, `R4` all contain `M1.5 Regime Layer` stage snapshots `[observed_in_runtime_output]`
- Confidence: High

### 2. Is The Current M2 Subject `ThesisState` Or `EpisodeState`?

- Document evidence:
  - frozen docs use `EpisodeState` consistently `[documented]`
- Implementation observation:
  - `domain.py` defines `EpisodeState`
  - `ThesisState = EpisodeState`
  - `ThesisStateMachine = EpisodeStateMachine` `[implementation_aligned_interpretation]`
- Runtime evidence:
  - runtime payload uses `episode_snapshot.episode_state` and never emits `thesis_state` `[observed_in_runtime_output]`
- Confidence: High
- Conclusion:
  - current canonical surface is `EpisodeState`
  - `ThesisState` is compatibility residue, not current primary spec surface `[implementation_aligned_interpretation]`

### 3. Are M5 / M6 Approvals Strongly Bound To State Progression?

- Document evidence:
  - docs freeze `Gate Approval` and `Ticket Approval`, but do not fully spell their state-machine binding `[documented]`
- Implementation observation:
  - `engine.py` enforces:
    - no Gate Approval => `WAITING_GATE_APPROVAL`
    - gate reject => `REJECTED`
    - gate approve => possible M6
    - no Ticket Approval => `WAITING_TICKET_APPROVAL`
    - ticket approve/reject => final status update `[implementation_aligned_interpretation]`
- Runtime evidence:
  - `R1`, `R2`, `R3`, `R4` directly show those progression states `[observed_in_runtime_output]`
- Confidence: High

### 4. Is `fair_value_estimate / fair_value_proxy` Governance Frozen?

- Document evidence:
  - `fair_value_estimate` is frozen as a research-side manual input
  - `fair_value_proxy` is required downstream
  - relation between the two is not frozen clearly `[documented]`
- Implementation observation:
  - live adapter sources `fair_value_estimate` from config-backed manual input
  - M3 sets `fair_value_proxy = research.fair_value_estimate` `[implementation_aligned_interpretation]`
- Runtime evidence:
  - replay output shows `fair_value_estimate=1.0685`
  - M3 emits `fair_value_proxy=1.0685` `[observed_in_runtime_output]`
- Confidence: Medium-High
- Remaining gap:
  - the rule exists behaviorally, but governance is not frozen clearly enough for upgrade work `[unresolved_gap]`

### 5. Are Blocker And Degraded Boundaries Sharp Enough?

- Document evidence:
  - sharp in some places: live missing IV, red gate, near-expiry ticket blocking `[documented]`
- Implementation observation:
  - current M5/M6 introduce a richer set of blockers and downgrade-only conditions `[implementation_aligned_interpretation]`
- Runtime evidence:
  - positive replay shows a degraded amber path due to event proximity
  - approval captures show boundary transitions
  - some blocker branches still rely on tests rather than sampled runtime outputs `[observed_in_runtime_output]`
- Confidence: Medium
- Remaining gap:
  - M5 / M6 blocker vs degraded rules must be frozen before upgrade `[unresolved_gap]`

---

## Test Evidence Crosswalk

| Test File | Main Acceptance Value |
| --- | --- |
| `tests/replay/test_acceptance_replays.py` | End-to-end replay acceptance for positive, degraded, negative, and reseed paths |
| `tests/integration/test_workflow.py` | Full workflow composition, approval boundaries, override logging, replay missing-IV regression |
| `tests/unit/test_module_rule_tables.py` | Stable behavior assertions for M1.5, M2, M3, M5, and M6 rule tables |
| `tests/unit/test_lseg_adapter.py` | Live OIS / IV blocker semantics and manual fair-value sourcing |
| `tests/unit/test_event_override.py` | Event override shape, TTL, and field-boundary enforcement |
| `tests/unit/test_cli_modes.py` | Replay/live mode separation and live RIC defaulting |

## Evidence Quality Summary

- Strongest evidence areas:
  - M0 normalization boundary
  - M1.5 formal existence
  - M5 / M6 approval-state progression
  - positive end-to-end replay path `[implementation_aligned_interpretation]`
- Medium-strength evidence areas:
  - M2 transition family beyond the positive path
  - M3 alternate watchlist states
  - M4 degraded draft path
  - M6 alternate admission paths `[implementation_aligned_interpretation]`
- Weakest evidence areas in this current evidence pack:
  - live successful positive path under current audit framing
  - live blocker runtime captures for every source failure type
  - runtime samples for invalidation / exhaustion / roll-attention branches `[unresolved_gap]`

## Bottom Line

- The current module portrait is evidence-backed enough to support freeze work.
- The biggest remaining evidence gaps are not around basic module existence; they are around alternate branches and live-path edge cases.
- That is enough to start a disciplined freeze-before-upgrade pass without changing code yet. `[implementation_aligned_interpretation]`
