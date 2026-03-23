# SHORT_EUR_V1_5_SSOT_TOPLEVEL

Status: `proposed_owner_ratification_for_v1_5_top_level_freeze`

## Scope Note

- This document is a `top-level freeze / ratification` document only. `[proposed_v1_5_freeze]`
- It does not change code, does not define module-level thresholds, and does not replace the later module freeze process. `[proposed_v1_5_freeze]`
- Where an exact standalone `v1` SSOT is not present in the current repo, `v1 original definition` is taken only from:
  - explicit legacy wording still retained in current docs
  - explicit fallback references to the `v1 event-driven path`
  - compatibility surfaces still present in current behavior `[implementation_aligned_interpretation]`

## Evidence Base

- Current frozen docs:
  - `docs/PROJECT_BRIEF.md`
  - `docs/INTERFACE_CONTRACTS.md`
  - `docs/ACCEPTANCE_TESTS.md`
  - `docs/ENGINEERING_PLAYBOOK.md`
  - `docs/architecture.md`
  - `docs/SSOT_v1.md` `[documented]`
- Current observed system behavior:
  - replay runtime outputs captured on `2026-03-16`
  - current workflow statuses:
    - `waiting_gate_approval`
    - `waiting_ticket_approval`
    - `ready_for_execution`
    - `rejected` `[observed_in_runtime_output]`
- Current behavior-aligned interpretation:
  - `RegimeDecision` already exists
  - `EpisodeSnapshot / EpisodeState` already exist
  - `ThesisState` survives as alias
  - live event metadata can still fall back to neutral defaults
  - Gate / Ticket approvals are already behaviorally workflow boundaries `[implementation_aligned_interpretation]`

---

## System Definition

- v1 original definition:
  - the prior top-level framing was a single-round `event-driven thesis` path; current v1.5 docs describe the new system as “no longer a single-round event-driven thesis”, which implies that this was the legacy v1 framing. `[documented]`
- current observed behavior:
  - runtime outputs already contain `regime_decision`, `episode_snapshot`, and downstream watchlist / draft / gate / ticket objects. `[observed_in_runtime_output]`
- current behavior-aligned interpretation:
  - live event metadata may still fall back to neutral defaults when no bridge exists. `[implementation_aligned_interpretation]`
- proposed v1.5 freeze:
  - Short EUR v1.5 is a research-led `regime-aware thesis / event-driven execution` PFTM workflow in which `RegimeDecision` owns the higher-level thesis, `EpisodeState / EpisodeSnapshot` own the tradable window, and event signals drive refresh, invalidation, and execution timing rather than acting as the sole thesis subject. `[proposed_v1_5_freeze]`
- why freeze this:
  - the system already behaves beyond pure event-driven v1, so the owner-level definition must catch up before module freeze proceeds. `[proposed_v1_5_freeze]`
- if not frozen:
  - later module work can drift between “event-driven thesis” and “regime-aware thesis” without anyone noticing that the top-level subject changed. `[proposed_v1_5_freeze]`

## Design Goal

- current frozen docs:
  - current docs already target a persistent macro regime on top, tradable episodes in the middle, and gated execution downstream. `[documented]`
- current observed behavior:
  - runtime output already materializes this layered shape as separate objects. `[observed_in_runtime_output]`
- proposed v1.5 freeze:
  - the design goal of v1.5 is to formalize the system as a layered decision chain:
    - research-layer regime ownership
    - episode-level trade-window ownership
    - downstream watchlist / research draft / gate / ticket execution handling `[proposed_v1_5_freeze]`
- why freeze this:
  - it tells every downstream module what top-level role it serves. `[proposed_v1_5_freeze]`
- if not frozen:
  - modules may be upgraded with incompatible assumptions about who owns thesis, who owns trigger, and who owns execution. `[proposed_v1_5_freeze]`

## In Scope / Out of Scope

### In Scope

- formal one-sentence system definition for v1.5 `[proposed_v1_5_freeze]`
- canonical top-level objects and naming surfaces `[proposed_v1_5_freeze]`
- top-level subject hierarchy `[proposed_v1_5_freeze]`
- event-layer role at top level `[proposed_v1_5_freeze]`
- approval workflow role at top level `[proposed_v1_5_freeze]`
- backward-compatibility policy for legacy v1 naming `[proposed_v1_5_freeze]`
- fair-value governance at top-contract level `[proposed_v1_5_freeze]`

### Out of Scope

- M2 transition table details `[proposed_v1_5_freeze]`
- M3 watchlist matrix details `[proposed_v1_5_freeze]`
- M5 gate matrix details `[proposed_v1_5_freeze]`
- M6 admission matrix details `[proposed_v1_5_freeze]`
- live adapter implementation or code patching `[proposed_v1_5_freeze]`

## Top-level Principles

- research-layer thesis ownership and execution-layer timing ownership must remain distinct. `[documented]`
- `signal_object != execution_object` remains mandatory. `[documented]`
- `regime_state` is not the same thing as “tradable now”. `[documented]`
- `EpisodeState` expresses a tradable window under a regime, not a replacement for regime. `[documented]`
- event is not the sole thesis subject in v1.5; it is a governed input into regime refresh, episode movement, invalidation, and execution timing. `[proposed_v1_5_freeze]`
- Gate Approval and Ticket Approval are workflow-governance subjects, not just decorative metadata. `[proposed_v1_5_freeze]`
- manual fair value fallback may remain in v1.5 as compatibility path, but it must not remain the default production owner. `[implementation_aligned_interpretation]`
- live neutral event fallback is a current-version fallback condition, not proof that the system is still event-driven v1 at the top level. `[proposed_v1_5_freeze]`

## Canonical Architecture

- v1 original definition:
  - legacy framing centered the system around an `event-driven thesis` path. `[documented]`
- current observed behavior:
  - the current chain is already:
    - `M0`
    - `M1`
    - `M1.5`
    - `M2`
    - `M3`
    - `M4`
    - `M5`
    - `Gate Approval`
    - `M6`
    - `Ticket Approval` `[observed_in_runtime_output]`
- proposed v1.5 freeze:
  - canonical architecture is:
    - Research Context
    - Driver Pack
    - Regime Decision
    - Episode Decision
    - Mispricing / Watchlist
    - Research Risk Draft
    - Final Gatekeeping
    - Manual Gate Approval
    - Final Execution Risk Ticket
    - Manual Ticket Approval `[proposed_v1_5_freeze]`
- why freeze this:
  - it makes clear that approvals sit inside the workflow contract, not outside the architecture. `[proposed_v1_5_freeze]`
- if not frozen:
  - later work may treat M5/M6 approvals as optional adornments rather than stage boundaries. `[proposed_v1_5_freeze]`

## Canonical Objects

### Canonical v1.5 Objects

- `CanonicalMarketContext` as the top-level normalized input boundary. `[implementation_aligned_interpretation]`
- `EventDriverPack` as the canonical driver evidence object. `[implementation_aligned_interpretation]`
- `RegimeDecision` as the canonical high-level thesis object. `[proposed_v1_5_freeze]`
- `EpisodeState / EpisodeSnapshot` as the canonical mid-layer tradable-window object. `[proposed_v1_5_freeze]`
- `TacticalFairValueProxy` as the canonical M3 valuation-reference surface. `[implementation_aligned_interpretation]`
- `WatchlistItem` as downstream regime-and-episode-aligned watchlist object; `WatchlistDecision` survives only as compatibility naming. `[implementation_aligned_interpretation]`
- `ExecutionReferenceZone` as the canonical M4 execution-reference surface. `[implementation_aligned_interpretation]`
- `ResearchRiskTemplate` as downstream research draft object; `ResearchTicketDraft` survives only as compatibility naming. `[implementation_aligned_interpretation]`
- `GateDecisionContract / GatekeepingDecision` as downstream blocker-downgrade timing object. `[implementation_aligned_interpretation]`
- `TicketAdmissionContract / ExecutionRiskTicket` as downstream admission-and-ticket object. `[implementation_aligned_interpretation]`
- `WorkflowBindingContract` as the canonical workflow approval-legality object. `[implementation_aligned_interpretation]`
- `EventOverride` as the only allowed live exception object. `[documented]`

### Non-canonical / Compatibility Objects

- `ThesisState`, `ThesisSnapshot`, and `ThesisStateMachine` are not canonical v1.5 objects. `[proposed_v1_5_freeze]`
- they remain compatibility surfaces only while v1-derived callers still exist. `[proposed_v1_5_freeze]`

### Why Freeze This

- object ownership is the foundation for every module-level contract. `[proposed_v1_5_freeze]`

### If Not Frozen

- downstream module freeze can become a fight over names instead of behavior. `[proposed_v1_5_freeze]`

## Top-level State Subjects

### Proposed v1.5 Subject Stack

- top thesis subject:
  - `RegimeDecision` `[proposed_v1_5_freeze]`
- tradable window subject:
  - `EpisodeState / EpisodeSnapshot` `[proposed_v1_5_freeze]`
- downstream execution-preparation subjects:
  - `Watchlist`
  - `Research Draft`
  - `Gate`
  - `Ticket` `[proposed_v1_5_freeze]`
- workflow-governance subjects:
  - `Gate Approval`
  - `Ticket Approval`
  - `WorkflowStatus` `[proposed_v1_5_freeze]`

### Current Evidence

- docs already freeze the separate existence of regime, episode, watchlist, gate, and ticket objects. `[documented]`
- runtime output already emits them as separate payload objects. `[observed_in_runtime_output]`

### Why Freeze This

- it answers the core owner question: “what is the system actually about at the top level?” `[proposed_v1_5_freeze]`

### If Not Frozen

- event, regime, episode, and approval states can be mixed together during upgrade design. `[proposed_v1_5_freeze]`

## Event Layer Positioning

### v1 Original Definition

- event was the central legacy thesis framing in the older v1 path. `[documented]`

### Current Observed Behavior

- event metadata is still visible throughout the current chain:
  - driver pack carries `event_name` and `event_window_active`
  - episode uses event context in transition reasoning
  - M4 carries event invalidation
  - M5 uses event proximity for gate downgrade / block `[observed_in_runtime_output]`
- current behavior-aligned interpretation:
  - live mode may still fall back to neutral event defaults when no bridge exists. `[implementation_aligned_interpretation]`

### Proposed v1.5 Freeze

- event is not the top-level thesis subject in v1.5. `[proposed_v1_5_freeze]`
- event is formally positioned as:
  - regime refresh trigger `[proposed_v1_5_freeze]`
  - episode trigger / invalidation factor `[proposed_v1_5_freeze]`
  - execution timing / gating input `[proposed_v1_5_freeze]`
  - fallback / degraded context only when live event metadata is unavailable `[proposed_v1_5_freeze]`
- event is not formally positioned as:
  - the sole thesis subject `[proposed_v1_5_freeze]`

### Live Event Neutral Fallback

- current observed behavior:
  - live mode can default to `event_name="Live market snapshot"`, `hours_to_event=999.0`, and `event_bias=0.0` if no `EventOverride` exists. `[implementation_aligned_interpretation]`
- proposed v1.5 freeze:
  - this neutral event fallback is an allowed current-version fallback condition, not a canonical event model. `[proposed_v1_5_freeze]`
- why freeze this:
  - it prevents people from mistaking “neutral fallback” for “event layer is optional / irrelevant”. `[proposed_v1_5_freeze]`
- if not frozen:
  - the next version can inherit a hidden contradiction between top-level event-driven execution and neutral live event behavior. `[proposed_v1_5_freeze]`

## Approval Workflow Positioning

### Current Frozen Docs

- `Gate Approval` and `Ticket Approval` already exist as formal decision points. `[documented]`

### Current Observed Behavior

- no gate approval => `waiting_gate_approval` `[observed_in_runtime_output]`
- gate approval only => `waiting_ticket_approval` and an M6 ticket object exists `[observed_in_runtime_output]`
- gate rejection => `rejected` before execution readiness `[observed_in_runtime_output]`
- ticket approval => `ready_for_execution` `[observed_in_runtime_output]`

### Proposed v1.5 Freeze

- Gate Approval and Ticket Approval must be promoted to formal workflow-contract states, not treated as loose attached fields. `[proposed_v1_5_freeze]`
- they are not market-thesis subjects, but they are official workflow-governance subjects. `[proposed_v1_5_freeze]`
- `WorkflowStatus` must be understood as part of the top-level workflow contract. `[proposed_v1_5_freeze]`

### Why Freeze This

- runtime already behaves this way; the owner-level contract should stop pretending approval is only decorative metadata. `[proposed_v1_5_freeze]`

### If Not Frozen

- module-level freeze may treat approvals as optional, which would break current workflow semantics. `[proposed_v1_5_freeze]`

## Backward Compatibility Policy

### EpisodeState

- proposed v1.5 freeze:
  - `EpisodeState` is the canonical naming surface in v1.5. `[proposed_v1_5_freeze]`

### ThesisState

- current observed behavior:
  - `ThesisState` still exists in implementation as alias to `EpisodeState`. `[implementation_aligned_interpretation]`
- proposed v1.5 freeze:
  - `ThesisState` is a `backward-compatible alias` in v1.5, not a canonical object. `[proposed_v1_5_freeze]`
  - in documentation, `ThesisState` should be treated as a deprecated legacy term and not used as the primary naming surface. `[proposed_v1_5_freeze]`
- why freeze this:
  - it preserves compatibility without splitting the SSOT. `[proposed_v1_5_freeze]`
- if not frozen:
  - upgrade docs, tests, and interfaces may alternate between two names for one subject. `[proposed_v1_5_freeze]`

### v1 Path Compatibility

- proposed v1.5 freeze:
  - compatibility support for the older `v1 event-driven path` may remain operationally available through rollback switches, but it is not the canonical v1.5 system definition. `[proposed_v1_5_freeze]`

## Non-goals

- reverting the v1.5 top-level definition back to single-round `event-driven thesis` `[proposed_v1_5_freeze]`
- treating live neutral event fallback as proof that regime-aware v1.5 is not active `[proposed_v1_5_freeze]`
- treating Gate Approval / Ticket Approval as mere comment fields `[proposed_v1_5_freeze]`
- letting `ThesisState` remain co-canonical with `EpisodeState` `[proposed_v1_5_freeze]`
- treating `fair_value_estimate` / `fair_value_proxy` as ungoverned helper-only numbers `[proposed_v1_5_freeze]`
- module-level threshold ratification in this document `[proposed_v1_5_freeze]`

## Top-level Risks

- naming ambiguity between `EpisodeState` and `ThesisState` can poison every later module freeze. `[proposed_v1_5_freeze]`
- event-layer ambiguity can make the next “event driven + 启动” version incoherent at the top level. `[proposed_v1_5_freeze]`
- approval-state ambiguity can split workflow semantics from market-state semantics. `[proposed_v1_5_freeze]`
- fair-value governance ambiguity can destabilize regime / episode / watchlist meaning. `[proposed_v1_5_freeze]`
- allowing current implementation behavior to masquerade as frozen truth would undermine owner ratification. `[proposed_v1_5_freeze]`

## Top-level Acceptance Criteria

- one-sentence system definition for v1.5 is explicitly frozen. `[proposed_v1_5_freeze]`
- v1.5 is explicitly ratified as `regime-aware thesis / event-driven execution`, not merely described as an implementation accident. `[proposed_v1_5_freeze]`
- `RegimeDecision` is explicitly frozen as the canonical high-level thesis object. `[proposed_v1_5_freeze]`
- `EpisodeState / EpisodeSnapshot` are explicitly frozen as the canonical tradable-window subject. `[proposed_v1_5_freeze]`
- `ThesisState` is explicitly classified as compatibility alias only. `[proposed_v1_5_freeze]`
- event-layer role is explicitly frozen as refresh / trigger / invalidation / timing input, not sole thesis subject. `[proposed_v1_5_freeze]`
- live neutral event fallback is explicitly classified as fallback current-state behavior, not top-level truth. `[proposed_v1_5_freeze]`
- Gate Approval / Ticket Approval are explicitly frozen as workflow-contract states. `[proposed_v1_5_freeze]`
- `TacticalFairValueProxy` is explicitly frozen as the canonical downstream valuation-reference surface. `[implementation_aligned_interpretation]`
- `fair_value_estimate` is explicitly classified as compatibility fallback only, not default production owner. `[implementation_aligned_interpretation]`
- `fair_value_proxy` is explicitly frozen as retained compatibility output, not the canonical valuation owner. `[implementation_aligned_interpretation]`
- the remaining owner decisions that block module-level freeze are separately listed in `V1_TO_V1_5_RATIFICATION_CHECKLIST.md`. `[proposed_v1_5_freeze]`

## Owner-Level Ratification Summary

- Answer to core question 1:
  - v1.5 one-sentence definition is the `System Definition` section above. `[proposed_v1_5_freeze]`
- Answer to core question 2:
  - yes, v1.5 should be formally ratified as upgraded from `event-driven thesis` to `regime-aware thesis / event-driven execution`. `[proposed_v1_5_freeze]`
- Answer to core question 3:
  - yes, the canonical subject stack should be:
    - `RegimeDecision`
    - `EpisodeState / EpisodeSnapshot`
    - downstream Watchlist / Research Draft / Gate / Ticket `[proposed_v1_5_freeze]`
- Answer to core question 4:
  - `ThesisState` should be treated as `backward-compatible alias`; in docs it should be treated as deprecated legacy naming, not canonical object. `[proposed_v1_5_freeze]`
- Answer to core question 5:
  - event should be positioned as:
    - regime refresh trigger
    - episode trigger / invalidation factor
    - execution timing / gating input
    - fallback / degraded context only when live event metadata is unavailable
    - not thesis main subject `[proposed_v1_5_freeze]`
- Answer to core question 6:
  - yes, M5 / M6 approvals should be promoted to formal workflow-contract states. `[proposed_v1_5_freeze]`
- Answer to core question 7:
  - `TacticalFairValueProxy` should be treated as the canonical downstream valuation-reference surface; `fair_value_estimate` may survive only as compatibility fallback and `fair_value_proxy` only as retained compatibility output. `[implementation_aligned_interpretation]`
- Answer to core question 8:
  - must freeze now:
    - system definition
    - canonical subject stack
    - M1.5 SSOT inclusion
    - `EpisodeState` canonical naming
    - `ThesisState` compatibility policy
    - event-layer positioning
    - live neutral fallback status
    - approval workflow contract
    - fair-value governance `[proposed_v1_5_freeze]`
  - can wait for module freeze:
    - M2 transition table
    - M3 watchlist matrix
    - M5 blocker matrix
    - M6 admission matrix
    - detailed audit-log naming alignment `[proposed_v1_5_freeze]`
