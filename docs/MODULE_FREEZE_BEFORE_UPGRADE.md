# MODULE_FREEZE_BEFORE_UPGRADE

Status: `pre_upgrade_freeze_checklist`

## Purpose

- This document lists the module and cross-module rules that should be explicitly frozen before any reshape / modify / upgrade work starts. `[implementation_aligned_interpretation]`
- It is intentionally not a code-change plan. `[implementation_aligned_interpretation]`

## Freeze Principle

- Freeze items here are not “nice to have”.
- They are the parts of the current system where:
  - the docs are under-specified
  - current runtime already behaves in a stable way
  - upgrade work would otherwise risk accidental semantic drift `[implementation_aligned_interpretation]`

## Priority Bands

- `P0`: freeze before any architecture or behavior change
- `P1`: freeze before module-level refactor or extension
- `P2`: freeze before hardening docs / acceptance / audit interfaces

---

## P0 Freeze Items

### P0-1. Canonical Mid-Layer Naming: `EpisodeState` vs `ThesisState`

- Current frozen docs: the official current contract is `EpisodeState`. `[documented]`
- Current runtime / implementation: runtime uses `episode_snapshot`, while implementation still preserves `ThesisState` aliases. `[observed_in_runtime_output]`
- Why freeze now: any upgrade touching state logic, event activation, or API payloads can accidentally split the naming surface if this is left implicit. `[implementation_aligned_interpretation]`
- What must become explicit:
  - whether `EpisodeState` is the only canonical name
  - whether `ThesisState` remains supported as compatibility alias
  - whether legacy CLI names remain intentionally accepted `[implementation_aligned_interpretation]`

### P0-2. M2 Transition Matrix And Reseed Semantics

- Current frozen docs: M2 must support episode versioning, expiry hint, and reseed after exhaustion, but the full transition matrix is not published. `[documented]`
- Current runtime / implementation: M2 already uses an explicit transition matrix plus invalidation / exhaustion / reseed precedence. `[implementation_aligned_interpretation]`
- Why freeze now: M2 is the semantic bridge between regime and tradeability; changing it accidentally changes the whole system. `[implementation_aligned_interpretation]`
- What must become explicit:
  - legal prior-state to next-state transitions
  - invalidation precedence
  - exhaustion precedence
  - reseed preconditions
  - which states are ticketable vs non-ticketable `[implementation_aligned_interpretation]`

### P0-3. M5 Blocker vs Downgrade Boundary

- Current frozen docs: some M5 blockers are frozen, but the complete blocker / downgrade matrix is not. `[documented]`
- Current runtime / implementation: current M5 already distinguishes hard blockers from downgrade-only conditions in a richer matrix. `[implementation_aligned_interpretation]`
- Why freeze now: this boundary directly controls whether the workflow stops, degrades to amber, or proceeds toward M6. `[implementation_aligned_interpretation]`
- What must become explicit:
  - which conditions are hard blockers
  - which conditions only cap / downgrade gate color
  - whether any blocker is allowed to downgrade instead in replay or live
  - how `basis_deviation_flag` should behave `[implementation_aligned_interpretation]`

### P0-4. M6 Ticket Admission Matrix

- Current frozen docs: red gate and near-expiry blocking are frozen, but the full M6 precondition list is not. `[documented]`
- Current runtime / implementation: M6 currently requires ticketable episode state, valid research draft, valid regime, approved tier, non-large deviation, and complete invalidation content. `[implementation_aligned_interpretation]`
- Why freeze now: upgrade work on event activation, entry logic, or manual workflows can easily widen or narrow ticket issuance accidentally. `[implementation_aligned_interpretation]`
- What must become explicit:
  - exact preconditions for ticket generation
  - which episode states may ticket
  - whether `pending_approval` ticket existence is part of the contract
  - what must be present in the ticket before human approval `[implementation_aligned_interpretation]`

### P0-5. Approval-State Binding Across M5 / M6

- Current frozen docs: two approval points exist, but the exact workflow-state binding is only partially described. `[documented]`
- Current runtime evidence:
  - no gate approval => `waiting_gate_approval`
  - gate approve => M6 exists and status becomes `waiting_ticket_approval`
  - gate reject => `rejected`
  - ticket approve => `ready_for_execution` `[observed_in_runtime_output]`
- Why freeze now: if upgrade work changes event activation or state machine semantics without freezing approval semantics, the workflow can become ambiguous for operators. `[implementation_aligned_interpretation]`
- What must become explicit:
  - whether Gate Approval is required before any M6 object may exist
  - whether Ticket Approval only changes status or may still alter ticket content
  - how `downgrade` should interact with `suggested_tier` and `approved_tier` `[implementation_aligned_interpretation]`

### P0-6. `fair_value_estimate` / `fair_value_proxy` Governance

- Current frozen docs: `fair_value_estimate` remains a manual research-layer input; `fair_value_proxy` exists downstream but is not fully governed relative to it. `[documented]`
- Current runtime / implementation:
  - live path sources `fair_value_estimate` from config-backed manual input
  - M3 currently sets `fair_value_proxy = fair_value_estimate`
  - runtime replay sample shows both equal `1.0685` `[observed_in_runtime_output]`
- Why freeze now: any upgrade that changes event-driven logic, mispricing logic, or signal models will collide with this assumption. `[implementation_aligned_interpretation]`
- What must become explicit:
  - whether `fair_value_proxy` is a direct passthrough
  - whether live fair value remains config-backed, per-run manual, or model-produced
  - whether future versions may let event logic influence fair value `[implementation_aligned_interpretation]`

### P0-7. Live Event Activation Model

- Current frozen docs: the system is already defined as `regime-aware thesis / event-driven execution`, but live event metadata is not yet fully automated. `[documented]`
- Current runtime / implementation: live mode defaults to neutral event metadata unless `EventOverride` is supplied. `[implementation_aligned_interpretation]`
- Why freeze now: your next planned version is explicitly `event driven + 启动`; that cannot be specified cleanly unless the current live event baseline is first frozen. `[implementation_aligned_interpretation]`
- What must become explicit:
  - whether neutral live defaults are still part of current-version truth
  - whether `EventOverride` remains the only live exception object
  - what “event activation” means operationally in the next version `[implementation_aligned_interpretation]`

---

## P1 Freeze Items

### P1-1. Replay-vs-Live Missing-IV Rule

- Current frozen docs: live missing IV blocks. `[documented]`
- Current runtime / implementation: replay missing IV is still allowed as regression path. `[implementation_aligned_interpretation]`
- Why freeze now: acceptance, fixtures, and future backtest compatibility depend on this asymmetry. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - keep asymmetry
  - remove asymmetry
  - or scope asymmetry only to replay fixtures `[implementation_aligned_interpretation]`

### P1-2. M1.5 Scoring Ownership

- Current frozen docs: M1.5 exists and must use research data only. `[documented]`
- Current runtime / implementation: scoring weights and thresholds are already concrete. `[implementation_aligned_interpretation]`
- Why freeze now: regime behavior can drift silently during upgrade if thresholds remain unowned. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - spec-owned thresholds
  - config-owned thresholds
  - implementation-owned thresholds with documented boundary behavior `[implementation_aligned_interpretation]`

### P1-3. M3 Helper-State Contract

- Current frozen docs: core watchlist fields are frozen; helper-state taxonomy is not. `[documented]`
- Current runtime / implementation: `regime_alignment_state`, `episode_alignment_state`, `divergence_state`, `iv_state`, and `watchlist_note_auto` already exist. `[implementation_aligned_interpretation]`
- Why freeze now: downstream docs, UI, notifications, and tests may start depending on these fields implicitly. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - contract field
  - helper field
  - internal-only diagnostic field `[implementation_aligned_interpretation]`

### P1-4. M4 Draft Validity And Confidence Semantics

- Current frozen docs: research draft fields are frozen; low-confidence live draft for missing IV is disallowed. `[documented]`
- Current runtime / implementation: `draft_confidence` and `is_valid` are already meaningful downstream controls. `[implementation_aligned_interpretation]`
- Why freeze now: M5/M6 are already behaviorally coupled to these fields. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - whether these are formal contract fields
  - whether replay degraded drafting remains allowed
  - whether confidence is descriptive only or rule-bearing `[implementation_aligned_interpretation]`

### P1-5. M6 Tier-Downgrade Semantics

- Current frozen docs: tiers exist through gate / ticket flow, but M6 downgrade details are not fully frozen. `[documented]`
- Current runtime / implementation: M6 can downgrade `HALF` to `STARTER` under near-event or medium-deviation conditions. `[implementation_aligned_interpretation]`
- Why freeze now: future event-driven activation will interact directly with event proximity and tier rules. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - whether M6 may still alter approved tier
  - whether tier downgrade belongs only in M5
  - whether downgrade should require renewed approval `[implementation_aligned_interpretation]`

---

## P2 Freeze Items

### P2-1. Minimum Audit / Log Contract

- Current frozen docs: playbook names a minimum log family. `[documented]`
- Current runtime / implementation: actual behavior leans on `stage_snapshots`, `audit_trail`, object-level logs such as `regime_change_log`, and explicit approval stages. `[implementation_aligned_interpretation]`
- Why freeze now: upgrade work needs a stable audit vocabulary, especially if modules are reshaped. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - preserve named logs
  - preserve stage snapshots
  - or define a new official audit contract mapping between them `[implementation_aligned_interpretation]`

### P2-2. M0 Provenance Contract

- Current frozen docs: provenance is conceptually required. `[documented]`
- Current runtime / implementation: `fetch_log`, `runtime_mode`, and `snapshot_assembly_log` are already exposed. `[implementation_aligned_interpretation]`
- Why freeze now: current observability is richer than the docs; this should be captured before refactors erase it accidentally. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - mandatory provenance fields
  - live vs replay provenance differences
  - error payload preservation rules `[implementation_aligned_interpretation]`

### P2-3. M3 / M4 / M5 / M6 Named-Log Alignment

- Current frozen docs: playbook uses explicit names like `watchlist_change_log`, `research_ticket_log`, `gate_decision_log`, `ticket_generation_log`, and `contract_roll_attention_log`. `[documented]`
- Current runtime / implementation: stage snapshots provide equivalent content but under different names. `[implementation_aligned_interpretation]`
- Why freeze now: acceptance artifacts and operational consumers need one agreed vocabulary. `[implementation_aligned_interpretation]`
- Freeze decision needed:
  - rename runtime logs to match docs
  - ratify current stage names
  - or maintain both via explicit mapping `[implementation_aligned_interpretation]`

---

## Freeze Order Recommendation

1. `EpisodeState` canonical naming
2. M2 transition matrix
3. M5 blocker / degraded matrix
4. M6 admission matrix
5. Gate / Ticket approval-state binding
6. fair-value governance
7. live event activation baseline
8. replay-vs-live IV asymmetry
9. M1.5 scoring ownership
10. audit / provenance contract

## Bottom Line

- The current system is already specific enough to run, test, and audit.
- The problem is not lack of behavior; it is lack of frozen ownership over key behavior.
- Before upgrade, the most important act is to turn the current implicit behavioral contract into an explicit frozen contract. `[implementation_aligned_interpretation]`
