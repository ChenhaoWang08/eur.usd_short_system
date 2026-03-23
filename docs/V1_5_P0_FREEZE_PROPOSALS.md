# V1_5_P0_FREEZE_PROPOSALS

Status: `proposed_owner_ratification_for_v1_5_p0_control_points`

## Overview

- This document is a `P0 control-point freeze / ratification` document only. `[proposed_v1_5_freeze]`
- It does not modify code, does not propose implementation patches, and does not replace later module-level freeze work. `[proposed_v1_5_freeze]`
- The purpose is to freeze the five control points that would otherwise keep causing rename drift, workflow drift, and repeated rework during the v1 -> v1.5 upgrade. `[proposed_v1_5_freeze]`

## Reading Rules

- `Current v1 wording` means only the wording that is explicitly present in current frozen docs, or a minimal behavior-aligned reconstruction where current frozen docs do not fully publish the rule. `[documented]`
- `Current observed behavior` means either direct replay/live output evidence captured on `2026-03-16` or stable current-system behavior visible in the implementation where runtime evidence is partial. `[observed_in_runtime_output]`
- `Proposed v1.5 freeze` is a ratification proposal for owner decision. It is not a claim that the current repo has already frozen the rule. `[proposed_v1_5_freeze]`
- Where runtime evidence is incomplete, the document says so explicitly instead of pretending the missing evidence is already frozen truth. `[proposed_v1_5_freeze]`

## Evidence Base

- Frozen documentation used:
  - `docs/PROJECT_BRIEF.md` `[documented]`
  - `docs/INTERFACE_CONTRACTS.md` `[documented]`
  - `docs/ACCEPTANCE_TESTS.md` `[documented]`
  - `docs/ENGINEERING_PLAYBOOK.md` `[documented]`
  - `docs/SPEC_BASELINE_V1.md` `[documented]`
  - `docs/MODULE_RULE_APPENDIX.md` `[documented]`
  - `docs/SHORT_EUR_V1_5_SSOT_TOPLEVEL.md` `[documented]`
  - `docs/V1_TO_V1_5_RATIFICATION_CHECKLIST.md` `[documented]`
- Runtime evidence used:
  - replay positive path with no approvals -> `waiting_gate_approval` and `overall_gate=amber` `[observed_in_runtime_output]`
  - replay gate approval only -> `waiting_ticket_approval` and `execution_risk_ticket.status=pending_approval` `[observed_in_runtime_output]`
  - replay gate + ticket approval -> `ready_for_execution` and `execution_risk_ticket.status=approved` `[observed_in_runtime_output]`
  - replay ticket approval without gate approval -> `ticket_approval` can currently appear while `execution_risk_ticket=null` `[observed_in_runtime_output]`
  - replay red-gate fixture -> `overall_gate=red`, `execution_risk_ticket=null`, workflow rejects on attempted advance `[observed_in_runtime_output]`
  - replay watchlist extraction -> `fair_value_estimate=1.0685` and `fair_value_proxy=1.0685` in the current sample output `[observed_in_runtime_output]`

---

## P0-1: M2 Transition Matrix

### A. Current v1 wording

- Current frozen docs define the canonical module output as `EpisodeState`, not `ThesisState`. `[documented]`
- Current frozen docs publish the legal state enum as:
  - `EPISODE_IDLE`
  - `EVENT_SHOCK`
  - `POLICY_REPRICING_START`
  - `MISPRICING_WINDOW`
  - `REPRICING_CONFIRMATION`
  - `EPISODE_EXHAUSTED`
  - `EPISODE_INVALIDATED` `[documented]`
- Current frozen docs require M2 to emit:
  - `episode_version_id`
  - `episode_expiry_hint`
  - `episode_parent_regime_id`
  - `state_transition_reason` `[documented]`
- Current frozen docs require legal reseed after `EPISODE_EXHAUSTED`, but they do not publish the full transition matrix, the exact transition precedence, or the downstream permission boundary by state. `[documented]`

### B. Current observed behavior

- Current runtime output emits `episode_snapshot.episode_state`, not `thesis_state`. `[observed_in_runtime_output]`
- Current replay positive path produced `episode_state = MISPRICING_WINDOW`. `[observed_in_runtime_output]`
- Current implementation still preserves `ThesisState = EpisodeState` and `ThesisSnapshot = EpisodeSnapshot` as compatibility aliases. `[implementation_aligned_interpretation]`
- Current implementation contains an explicit transition matrix, explicit invalidation and exhaustion inference, and explicit reseed eligibility logic. `[implementation_aligned_interpretation]`
- Current implementation allows M3 to observe all episode states, but active watchlist behavior is effectively shut off for `EPISODE_IDLE`, `EPISODE_EXHAUSTED`, and `EPISODE_INVALIDATED`. `[implementation_aligned_interpretation]`
- Current implementation allows M4 to run structurally for all states, but draft validity is false for `EPISODE_IDLE`, `EPISODE_EXHAUSTED`, and `EPISODE_INVALIDATED`. `[implementation_aligned_interpretation]`
- Current implementation allows M6 ticket generation only for `MISPRICING_WINDOW` and `REPRICING_CONFIRMATION`. `[implementation_aligned_interpretation]`
- Current runtime evidence in this freeze round covers the positive path well, but does not directly observe every exhaustion, invalidation, and reseed branch in output form. `[observed_in_runtime_output]`

### C. Current ambiguity / drift

- `missing freeze`: the current frozen docs do not publish the legal transition graph in one authoritative place. `[implementation_aligned_interpretation]`
- `doc ambiguity`: the current frozen docs use `EpisodeState` canonically, but compatibility aliases still keep `ThesisState` visible at the implementation surface. `[implementation_aligned_interpretation]`
- `missing freeze`: current frozen docs do not explicitly state which states are allowed to remain watchlist-visible, draftable, or ticketable downstream. `[implementation_aligned_interpretation]`
- `implementation bug`: current implementation appears to allow some `EPISODE_EXHAUSTED -> active state` reopenings even when `episode_reseed_eligible=false`, which is broader than the narrower documented reseed intent. `[implementation_aligned_interpretation]`

### D. Proposed v1.5 freeze

- Canonical wording: `M2 is owned by EpisodeState / EpisodeSnapshot. ThesisState is not a canonical v1.5 subject; it survives only as a backward-compatible alias.` `[proposed_v1_5_freeze]`
- Canonical wording: `M2 must publish a legal transition system, a legal reseed rule, and a downstream-permission boundary that all later modules inherit without reinterpretation.` `[proposed_v1_5_freeze]`

#### Legal state set

| State | Canonical meaning | Downstream implication | Source category |
| --- | --- | --- | --- |
| `EPISODE_IDLE` | No active tradable short EUR episode is open under the current regime. | M3 may observe; watchlist must be `off`; M4 draft must not be valid; M6 ticket is forbidden. | `[proposed_v1_5_freeze]` |
| `EVENT_SHOCK` | A catalyst is active, but the episode is still in initial shock discovery rather than confirmed repricing. | M3 may observe and classify; M4 draft may exist; M6 ticket is forbidden. | `[proposed_v1_5_freeze]` |
| `POLICY_REPRICING_START` | Research drivers are aligning and repricing has begun, but the tradable gap is not yet fully expressed. | M3 may observe and classify; M4 draft may exist; M6 ticket is forbidden. | `[proposed_v1_5_freeze]` |
| `MISPRICING_WINDOW` | Drivers are aligned while price still shows a material price-vs-signal gap. | M3 active watchlist allowed; M4 valid draft allowed; M6 ticket allowed. | `[proposed_v1_5_freeze]` |
| `REPRICING_CONFIRMATION` | Drivers remain aligned and price has started to confirm the short EUR thesis. | M3 active watchlist allowed; M4 valid draft allowed; M6 ticket allowed. | `[proposed_v1_5_freeze]` |
| `EPISODE_EXHAUSTED` | The current episode version has run out of tradable edge; regime may still survive. | M3 may observe; watchlist must not stay active on the old window; M4 valid draft forbidden; M6 ticket forbidden. | `[proposed_v1_5_freeze]` |
| `EPISODE_INVALIDATED` | The current episode is invalid under current regime/event/driver evidence. | M3 may observe; watchlist must be `off`; M4 valid draft forbidden; M6 ticket forbidden. | `[proposed_v1_5_freeze]` |

#### Legal transition rules

- Self-hold is legal for every `EpisodeState`. `[proposed_v1_5_freeze]`
- `episode_version_id` must change on legal reseed into a new active episode. `[proposed_v1_5_freeze]`

| From state | Legal next states | Special condition | Source category |
| --- | --- | --- | --- |
| `EPISODE_IDLE` | `EVENT_SHOCK`, `POLICY_REPRICING_START`, `EPISODE_INVALIDATED` | `EPISODE_IDLE` self-hold remains legal. | `[proposed_v1_5_freeze]` |
| `EVENT_SHOCK` | `POLICY_REPRICING_START`, `EPISODE_EXHAUSTED`, `EPISODE_INVALIDATED` | `EVENT_SHOCK` self-hold remains legal. | `[proposed_v1_5_freeze]` |
| `POLICY_REPRICING_START` | `MISPRICING_WINDOW`, `REPRICING_CONFIRMATION`, `EPISODE_EXHAUSTED`, `EPISODE_INVALIDATED` | `POLICY_REPRICING_START` self-hold remains legal. | `[proposed_v1_5_freeze]` |
| `MISPRICING_WINDOW` | `REPRICING_CONFIRMATION`, `EPISODE_EXHAUSTED`, `EPISODE_INVALIDATED` | `MISPRICING_WINDOW` self-hold remains legal. | `[proposed_v1_5_freeze]` |
| `REPRICING_CONFIRMATION` | `EPISODE_EXHAUSTED`, `EPISODE_INVALIDATED` | `REPRICING_CONFIRMATION` self-hold remains legal. | `[proposed_v1_5_freeze]` |
| `EPISODE_EXHAUSTED` | `EPISODE_IDLE`, `EVENT_SHOCK`, `POLICY_REPRICING_START`, `MISPRICING_WINDOW`, `REPRICING_CONFIRMATION`, `EPISODE_INVALIDATED` | Any move from `EPISODE_EXHAUSTED` into an active state requires `episode_reseed_eligible=true` and a new `episode_version_id`. | `[proposed_v1_5_freeze]` |
| `EPISODE_INVALIDATED` | `EPISODE_IDLE`, `EVENT_SHOCK` | Re-entry from invalidation must behave like a fresh episode context rather than reviving the invalidated window. | `[proposed_v1_5_freeze]` |

#### Priority rules

| Priority order | Canonical rule | Source category |
| --- | --- | --- |
| `1` | `EPISODE_INVALIDATED` dominates all other active-state interpretations. | `[proposed_v1_5_freeze]` |
| `2` | If the higher-level regime is `neutral`, the canonical state is `EPISODE_IDLE` unless invalidation already dominates. | `[proposed_v1_5_freeze]` |
| `3` | `EPISODE_EXHAUSTED` closes the current episode version before any downstream ticket path may continue. | `[proposed_v1_5_freeze]` |
| `4` | `reseed` is not a separate state; it is an admission rule that allows `EPISODE_EXHAUSTED` to reopen into a new active episode version under the same favorable regime. | `[proposed_v1_5_freeze]` |
| `5` | Among non-terminal active states, the canonical ordering is `REPRICING_CONFIRMATION` -> `MISPRICING_WINDOW` -> `POLICY_REPRICING_START` -> `EVENT_SHOCK` -> `EPISODE_IDLE` when evaluating the final active-state label. | `[proposed_v1_5_freeze]` |

#### Downstream permission boundary

| Episode state | M3 active watchlist allowed | M4 valid research draft allowed | M6 ticket allowed | Source category |
| --- | --- | --- | --- | --- |
| `EPISODE_IDLE` | No | No | No | `[proposed_v1_5_freeze]` |
| `EVENT_SHOCK` | Yes | Yes | No | `[proposed_v1_5_freeze]` |
| `POLICY_REPRICING_START` | Yes | Yes | No | `[proposed_v1_5_freeze]` |
| `MISPRICING_WINDOW` | Yes | Yes | Yes | `[proposed_v1_5_freeze]` |
| `REPRICING_CONFIRMATION` | Yes | Yes | Yes | `[proposed_v1_5_freeze]` |
| `EPISODE_EXHAUSTED` | No | No | No | `[proposed_v1_5_freeze]` |
| `EPISODE_INVALIDATED` | No | No | No | `[proposed_v1_5_freeze]` |

### E. Why this must be frozen now

- M2 is the bridge between regime ownership and downstream tradability, so naming drift or state drift here multiplies into M3, M4, M5, and M6. `[proposed_v1_5_freeze]`
- If legal reseed is not frozen now, the next upgrade can silently revive dead episodes or accidentally block legitimate reopenings. `[proposed_v1_5_freeze]`
- If ticketable vs non-ticketable states are not frozen now, later upgrades can widen or narrow M6 admission without anyone noticing that M2 semantics changed. `[proposed_v1_5_freeze]`

### F. Owner decision required

- Ratify `EpisodeState / EpisodeSnapshot` as the only canonical M2 naming surface. `[proposed_v1_5_freeze]`
- Ratify that `ThesisState` remains compatibility-only, not co-canonical. `[proposed_v1_5_freeze]`
- Ratify that any `EPISODE_EXHAUSTED -> active state` move requires `episode_reseed_eligible=true` and a new `episode_version_id`. `[proposed_v1_5_freeze]`
- Ratify the downstream permission rule that only `MISPRICING_WINDOW` and `REPRICING_CONFIRMATION` are ticketable. `[proposed_v1_5_freeze]`

### G. Upgrade impact

- Affected modules:
  - `M2`
  - `M3`
  - `M4`
  - `M5`
  - `M6`
  - engine workflow serialization
  - CLI and replay docs `[proposed_v1_5_freeze]`
- Blocks next-stage module upgrade: `Yes`. `[proposed_v1_5_freeze]`
- Backward compatibility impact: `ThesisState` and `ThesisSnapshot` may remain as compatibility aliases without remaining canonical. `[proposed_v1_5_freeze]`

### H. Rollback implication

- If owner rejects the proposed M2 freeze, the repo can retain `EpisodeState` as the emitted surface while keeping the current alias layer open. `[proposed_v1_5_freeze]`
- If owner rejects the reseed strictness rule, compatibility can temporarily preserve current broader reopen behavior, but that would leave M2 semantics officially unresolved and would still block a clean module-upgrade freeze. `[proposed_v1_5_freeze]`

---

## P0-2: M5 Blocker / Downgrade Matrix

### A. Current v1 wording

- Current frozen docs say M5 must use IBKR realtime data and must remain a timing-only layer that cannot create or rewrite the regime thesis. `[documented]`
- Current frozen docs require M5 to emit:
  - `ta_signal`
  - `price_action_signal`
  - `overall_gate`
  - `suggested_tier`
  - `final_gate_note_auto` `[documented]`
- Current frozen docs explicitly require blocking when `regime_state=short_eur_invalid`. `[documented]`
- Current frozen docs explicitly require blocking when the front contract is too close to expiry. `[documented]`
- Current frozen docs allow `overall_gate` to be `amber` or `green` on positive paths, but do not publish a full blocker-vs-downgrade matrix. `[documented]`

### B. Current observed behavior

- Current implementation emits `overall_gate` from the legal set `{red, amber, green}` and `suggested_tier` from `{none, starter, half}`. `[implementation_aligned_interpretation]`
- Current implementation treats the following as hard blockers:
  - `regime_invalid`
  - `watchlist_off`
  - `research_ticket_invalid`
  - `missing_days_to_expiry`
  - `missing_exec_last`
  - `execution_stale`
  - `event_too_close`
  - `contract_too_close`
  - `spread_too_wide` `[implementation_aligned_interpretation]`
- Current implementation treats the following as downgrade or caution reasons:
  - `medium_deviation`
  - `large_deviation`
  - `event_near`
  - `expiry_near`
  - `basis_deviation_flag`
  - `regime_neutral` `[implementation_aligned_interpretation]`
- Current implementation treats `research_entry_zone = null` as `deviation_state = LARGE`, which behaviorally forces a red gate through the deviation path. `[implementation_aligned_interpretation]`
- Current replay positive path emits `overall_gate = amber` and supports downstream ticket creation after gate approval. `[observed_in_runtime_output]`
- Current replay red-gate fixture emits `overall_gate = red`, `execution_risk_ticket = null`, and workflow rejection even when manual `gate_action=approve` and `ticket_action=approve` are supplied. `[observed_in_runtime_output]`
- Current replay red-gate fixture still serializes a combined reason string such as `event_near,contract_too_close`, which mixes downgrade-like and blocker-like reasons in one field. `[observed_in_runtime_output]`

### C. Current ambiguity / drift

- `missing freeze`: current frozen docs do not publish the full M5 blocker / downgrade matrix. `[implementation_aligned_interpretation]`
- `doc ambiguity`: current frozen docs do not explicitly classify `watchlist_off`, `invalid draft`, `event too close`, `deviation unavailable`, and `spread too wide` into blocker vs downgrade buckets. `[implementation_aligned_interpretation]`
- `implementation extension`: current implementation distinguishes many more blocker and downgrade conditions than the baseline currently names. `[implementation_aligned_interpretation]`
- `doc ambiguity`: current runtime reason serialization mixes downgrade and hard-blocker explanations into one field, which makes the audit semantics less explicit than the underlying behavior. `[implementation_aligned_interpretation]`

### D. Proposed v1.5 freeze

- Canonical wording: `M5 must output one of {red, amber, green} and one of {none, starter, half}; hard blockers dominate downgrade rules, and a red gate may never be manually advanced into M6.` `[proposed_v1_5_freeze]`
- Canonical wording: `M5 is the final execution-timing boundary, not a thesis-rewrite boundary.` `[proposed_v1_5_freeze]`

#### Legal output set

| Field | Legal values | Canonical meaning | Source category |
| --- | --- | --- | --- |
| `overall_gate` | `red`, `amber`, `green` | Final gate color after applying blocker priority and downgrade caps. | `[proposed_v1_5_freeze]` |
| `suggested_tier` | `none`, `starter`, `half` | Suggested size tier before manual gate approval resolves the approved tier. | `[proposed_v1_5_freeze]` |

#### Hard-blocker matrix

| Condition | Canonical classification | Mandatory gate result | Follow-on effect | Source category |
| --- | --- | --- | --- | --- |
| `regime_state = short_eur_invalid` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `watchlist_status = off` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `research draft invalid` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `days_to_expiry missing` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `exec_last missing` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `execution snapshot stale` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `event too close` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `contract too close` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `spread too wide` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `deviation unavailable` or `research_entry_zone = null` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |
| `live-vs-research deviation = large` | Hard blocker | `red / none` | Workflow cannot advance to M6. | `[proposed_v1_5_freeze]` |

#### Downgrade / caution matrix

| Condition | Canonical classification | Canonical effect | Source category |
| --- | --- | --- | --- |
| `medium_deviation` | Downgrade | Cap to `amber / starter`; do not auto-block. | `[proposed_v1_5_freeze]` |
| `event_near` | Downgrade | Cap to `amber / starter`; do not auto-block. | `[proposed_v1_5_freeze]` |
| `expiry_near` | Downgrade | Cap to `amber / starter`; do not auto-block. | `[proposed_v1_5_freeze]` |
| `basis_deviation_flag` | Caution downgrade | May cap `green` to `amber / starter`; does not by itself force `red`. | `[proposed_v1_5_freeze]` |
| `regime_neutral` | Caution downgrade | May cap `green` to `amber / starter`; does not by itself rewrite regime or create a valid green-through-neutral shortcut. | `[proposed_v1_5_freeze]` |

#### Priority rule

| Priority order | Canonical rule | Source category |
| --- | --- | --- |
| `1` | Hard blockers override the base gate table and override any downgrade-only rule. | `[proposed_v1_5_freeze]` |
| `2` | If no hard blocker exists, downgrade rules may cap color or tier but may not create a green result out of a non-green base case. | `[proposed_v1_5_freeze]` |
| `3` | `red` is terminal for downstream ticket admission; manual approval may not convert `red` into an admissible M6 path. | `[proposed_v1_5_freeze]` |

#### Manual-approval interaction

- Canonical wording: `Gate Approval` may record human judgment, but it may not advance a `red` gate into ticket generation. `[proposed_v1_5_freeze]`
- Canonical wording: `approve` or `downgrade` on a red gate are not legal advancing actions in the canonical workflow contract. `[proposed_v1_5_freeze]`

### E. Why this must be frozen now

- M5 is the last system-owned admission boundary before manual execution ticket generation, so blocker-vs-downgrade ambiguity directly changes whether the workflow stops or continues. `[proposed_v1_5_freeze]`
- If `red` vs `amber` semantics are not frozen now, later upgrades can accidentally turn hard blockers into warnings or warnings into hard blockers without owner ratification. `[proposed_v1_5_freeze]`
- If `deviation unavailable` is not frozen now, future work on fair value or draft logic can break M5 admission silently. `[proposed_v1_5_freeze]`

### F. Owner decision required

- Ratify the hard-blocker list, especially:
  - `watchlist_off`
  - `research draft invalid`
  - `deviation unavailable`
  - `spread_too_wide` `[proposed_v1_5_freeze]`
- Ratify that `red` may not be manually advanced into M6 under any circumstances. `[proposed_v1_5_freeze]`
- Ratify whether reason serialization must conceptually separate `hard_blockers` from `downgrade_reasons`, even if field-shape cleanup is deferred. `[proposed_v1_5_freeze]`

### G. Upgrade impact

- Affected modules:
  - `M5`
  - `M6`
  - workflow engine
  - approval-state contract
  - acceptance docs and replay expectations `[proposed_v1_5_freeze]`
- Blocks next-stage module upgrade: `Yes`. `[proposed_v1_5_freeze]`
- Backward compatibility impact: current gate colors and tier vocabulary can remain unchanged; the freeze mainly clarifies semantics and priority. `[proposed_v1_5_freeze]`

### H. Rollback implication

- If owner rejects the full blocker matrix, the repo can still keep the high-level documented boundary that `short_eur_invalid` and too-close expiry block, but the richer current behavior would remain unofficial and therefore unstable for the next upgrade. `[proposed_v1_5_freeze]`
- If owner rejects the `red cannot advance` rule, approval-state binding becomes structurally ambiguous and would still block clean workflow-contract freeze downstream. `[proposed_v1_5_freeze]`

---

## P0-3: M6 Admission Matrix

### A. Current v1 wording

- Current frozen docs require M6 to produce final `trade_ticket_final`. `[documented]`
- Current frozen docs require M6 to include:
  - `parent_regime_id`
  - `episode_version_id`
  - `contract_continuity_note`
  - `roll_attention_flag`
  - `reentry_allowed_after_exhaustion` `[documented]`
- Current frozen docs explicitly require that `overall_gate=red` forbids ticket issuance. `[documented]`
- Current frozen docs explicitly forbid auto-renew and auto-roll behavior. `[documented]`
- Current frozen docs do not publish the full M6 admission set, the exact null-ticket conditions, or the formal status role of `pending_approval`. `[documented]`

### B. Current observed behavior

- Current implementation refuses ticket generation when any of the following fail:
  - `overall_gate != red`
  - `approved_tier != none`
  - `front_contract exists`
  - `days_to_expiry > too_close threshold`
  - `research draft is valid`
  - `risk budget > 0`
  - `regime_state != short_eur_invalid`
  - `episode_invalidation exists`
  - `regime_invalidation exists`
  - `event_invalidation exists`
  - `episode_state in {MISPRICING_WINDOW, REPRICING_CONFIRMATION}`
  - `deviation_state != large` `[implementation_aligned_interpretation]`
- Current implementation generates `ExecutionRiskTicket.status = pending_approval` before manual ticket approval. `[implementation_aligned_interpretation]`
- Current implementation can downgrade a `half` tier to `starter` inside M6 when `event_proximity_state = near` or `deviation_state = medium`. `[implementation_aligned_interpretation]`
- Current replay gate-approve path emits `status = waiting_ticket_approval` and `execution_risk_ticket.status = pending_approval`. `[observed_in_runtime_output]`
- Current replay gate + ticket approve path emits `status = ready_for_execution` and `execution_risk_ticket.status = approved`. `[observed_in_runtime_output]`
- Current red-gate replay path emits `execution_risk_ticket = null`. `[observed_in_runtime_output]`

### C. Current ambiguity / drift

- `missing freeze`: current frozen docs do not publish the minimum M6 admission set. `[implementation_aligned_interpretation]`
- `missing freeze`: current frozen docs do not explicitly say when the system must output `null ticket`. `[implementation_aligned_interpretation]`
- `implementation extension`: current implementation already treats `pending_approval` as a meaningful ticket status, but this is not yet frozen as a contract field. `[implementation_aligned_interpretation]`
- `implementation extension`: current implementation lets M6 cap `half -> starter` under `event_near` and `medium_deviation`, but this sizing authority is not yet explicitly frozen. `[implementation_aligned_interpretation]`

### D. Proposed v1.5 freeze

- Canonical wording: `M6 may speak only after non-red gate admission, valid gate approval, and a satisfied minimum admission set; otherwise the canonical output is null ticket.` `[proposed_v1_5_freeze]`
- Canonical wording: `pending_approval` is a formal contract status of a generated but not yet approved execution ticket.` `[proposed_v1_5_freeze]`

#### Minimum admission set

| Admission condition | Canonical rule | Source category |
| --- | --- | --- |
| `overall_gate` | Must not be `red`. | `[proposed_v1_5_freeze]` |
| `approved_tier` | Must be one of `starter` or `half`. | `[proposed_v1_5_freeze]` |
| `front_contract` | Must be present. | `[proposed_v1_5_freeze]` |
| `days_to_expiry` | Must be greater than the `too_close` threshold. | `[proposed_v1_5_freeze]` |
| `research draft validity` | `research_risk_template.is_valid` must be true. | `[proposed_v1_5_freeze]` |
| `research_entry_zone` | Must be present. | `[proposed_v1_5_freeze]` |
| `risk budget` | Must be positive. | `[proposed_v1_5_freeze]` |
| `regime_state` | Must not be `short_eur_invalid`. | `[proposed_v1_5_freeze]` |
| `episode_state` | Must be one of `MISPRICING_WINDOW` or `REPRICING_CONFIRMATION`. | `[proposed_v1_5_freeze]` |
| `deviation_state` | Must not be `large`. | `[proposed_v1_5_freeze]` |
| `episode_invalidation` | Must be present. | `[proposed_v1_5_freeze]` |
| `regime_invalidation` | Must be present. | `[proposed_v1_5_freeze]` |
| `event_invalidation` | Must be present. | `[proposed_v1_5_freeze]` |

#### Admission effect by factor

| Factor | Canonical role in M6 admission | Source category |
| --- | --- | --- |
| `Gate Approval` | Required before M6 may exist as an object. | `[proposed_v1_5_freeze]` |
| `approved_tier` | `none` blocks; `starter` admits; `half` admits subject to later M6 risk shaping. | `[proposed_v1_5_freeze]` |
| `research draft validity` | Invalid draft blocks and forces null ticket. | `[proposed_v1_5_freeze]` |
| `expiry distance` | `too_close` blocks; `near` is allowed with continuity attention and no auto-roll; `safe` is normal. | `[proposed_v1_5_freeze]` |
| `event proximity` | `too_close` must already be blocked upstream; `near` may downgrade `half -> starter` and change event-handling rules; `far` allows normal sizing. | `[proposed_v1_5_freeze]` |

#### Null-ticket conditions

| Situation | Canonical output | Source category |
| --- | --- | --- |
| No gate approval yet | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| Gate approval is `reject` | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| `overall_gate = red` | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| `approved_tier = none` | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| Invalid research draft or missing `research_entry_zone` | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| Missing contract or too-close expiry | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| Missing required invalidation fields | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |
| Episode state outside `{MISPRICING_WINDOW, REPRICING_CONFIRMATION}` | `execution_risk_ticket = null` | `[proposed_v1_5_freeze]` |

#### Formal status set

| Ticket status | Canonical meaning | Source category |
| --- | --- | --- |
| `pending_approval` | Ticket exists and has passed system admission, but has not passed manual ticket approval. | `[proposed_v1_5_freeze]` |
| `approved` | Ticket exists and has passed manual ticket approval. | `[proposed_v1_5_freeze]` |
| `rejected` | Ticket existed but was rejected at ticket approval. | `[proposed_v1_5_freeze]` |

### E. Why this must be frozen now

- M6 is where the workflow stops being a research chain and becomes an execution-ready object, so admission drift here changes the operational meaning of the whole system. `[proposed_v1_5_freeze]`
- If `pending_approval` is not frozen now, later workflow work can accidentally treat ticket existence as post-approval only, which would break current operator semantics. `[proposed_v1_5_freeze]`
- If `half -> starter` downgrade ownership is not frozen now, M5 and M6 can keep fighting over who owns the final size tier. `[proposed_v1_5_freeze]`

### F. Owner decision required

- Ratify `pending_approval` as a formal ticket contract status. `[proposed_v1_5_freeze]`
- Ratify the minimum admission set, especially:
  - ticketable episode states
  - required invalidation fields
  - null-ticket rules `[proposed_v1_5_freeze]`
- Ratify whether M6 may retain the current authority to cap `half -> starter` under `event_near` or `medium_deviation`, or whether that authority should later move fully upstream to M5. `[proposed_v1_5_freeze]`

### G. Upgrade impact

- Affected modules:
  - `M6`
  - workflow engine
  - approval-state contract
  - acceptance replay expectations
  - downstream execution consumers `[proposed_v1_5_freeze]`
- Blocks next-stage module upgrade: `Yes`. `[proposed_v1_5_freeze]`
- Backward compatibility impact: current ticket field names and status names can remain; the freeze mainly formalizes when they are legal. `[proposed_v1_5_freeze]`

### H. Rollback implication

- If owner rejects `pending_approval` as canonical, the system can temporarily keep emitting it as a runtime status while treating it as non-canonical implementation behavior, but that would leave the workflow contract unresolved. `[proposed_v1_5_freeze]`
- If owner rejects the full admission set, the repo can preserve the minimal documented rule that `red` forbids ticketing, but the richer current admission behavior would remain unofficial and unstable for upgrade work. `[proposed_v1_5_freeze]`

---

## P0-4: Approval-State Binding

### A. Current v1 wording

- Current frozen docs explicitly retain only two manual intervention points:
  - `Gate Approval`
  - `Ticket Approval` `[documented]`
- Current frozen docs do not yet publish a single authoritative workflow-state table tying approvals to object existence and workflow status. `[documented]`
- Current top-level freeze work already proposes that approvals are workflow-governance subjects rather than decorative metadata, but this is not yet the formal P0 freeze for the control-point layer. `[documented]`

### B. Current observed behavior

- Current implementation already exposes workflow statuses:
  - `waiting_gate_approval`
  - `waiting_ticket_approval`
  - `ready_for_execution`
  - `rejected` `[implementation_aligned_interpretation]`
- Current replay evidence shows:
  - no gate approval -> `waiting_gate_approval` `[observed_in_runtime_output]`
  - gate approve on amber path -> `waiting_ticket_approval` and a pending ticket `[observed_in_runtime_output]`
  - gate approve + ticket approve -> `ready_for_execution` `[observed_in_runtime_output]`
  - gate reject -> `rejected` `[observed_in_runtime_output]`
- Current replay red-gate evidence shows:
  - red gate with no approval still returns `waiting_gate_approval` `[observed_in_runtime_output]`
  - red gate with `gate_action=reject` returns `rejected` `[observed_in_runtime_output]`
  - red gate with `gate_action=downgrade` also returns `rejected` `[observed_in_runtime_output]`
  - red gate with `gate_action=approve` and `ticket_action=approve` still returns `rejected` and `execution_risk_ticket=null` `[observed_in_runtime_output]`
- Current replay evidence also shows a workflow-contract anomaly:
  - `ticket_approval` can currently appear in output while `gate_approval=null` and `execution_risk_ticket=null` `[observed_in_runtime_output]`

### C. Current ambiguity / drift

- `missing freeze`: current frozen docs do not yet bind approval actions, workflow statuses, and object existence into one authoritative contract. `[implementation_aligned_interpretation]`
- `implementation bug`: current output can serialize `ticket_approval` when no ticket exists. `[observed_in_runtime_output]`
- `doc ambiguity`: current system behavior treats approvals as workflow boundaries, but current docs do not yet fully state whether `red` should wait for operator rejection or auto-reject immediately. `[implementation_aligned_interpretation]`
- `doc ambiguity`: current system behavior records non-advancing actions such as `approve` or `downgrade` on a red gate, but current frozen docs do not define whether those are legal inputs or merely tolerated operator traces. `[implementation_aligned_interpretation]`

### D. Proposed v1.5 freeze

- Canonical wording: `Gate Approval` and `Ticket Approval` are formal workflow-contract stages, not auxiliary metadata. `[proposed_v1_5_freeze]`
- Canonical wording: `WorkflowStatus` is part of the top-level contract and must remain audit-visible. `[proposed_v1_5_freeze]`

#### Legal workflow status set

| Workflow status | Canonical meaning | Object-existence rule | Source category |
| --- | --- | --- | --- |
| `waiting_gate_approval` | M5 gate exists, but no valid gate approval action has been applied yet. | `execution_risk_ticket` must be `null`; `ticket_approval` must be `null`. | `[proposed_v1_5_freeze]` |
| `waiting_ticket_approval` | Gate approval has admitted the path, M6 ticket exists, and ticket approval has not yet been applied. | `execution_risk_ticket.status` must be `pending_approval`; `ticket_approval` must be `null`. | `[proposed_v1_5_freeze]` |
| `ready_for_execution` | Ticket exists and ticket approval has approved it. | `execution_risk_ticket.status` must be `approved`. | `[proposed_v1_5_freeze]` |
| `rejected` | Workflow is terminally rejected by red gate, gate reject, ticket reject, or an admission failure that forbids M6. | `execution_risk_ticket` may be `null` or may exist with `status=rejected` if rejection happened after ticket creation. | `[proposed_v1_5_freeze]` |

#### Legal action sets

| Approval object | Legal actions | Source category |
| --- | --- | --- |
| `GateApproval.action` | `approve`, `downgrade`, `reject` | `[proposed_v1_5_freeze]` |
| `TicketApproval.action` | `approve`, `reject` | `[proposed_v1_5_freeze]` |

#### Object-existence binding rules

| Contract rule | Canonical wording | Source category |
| --- | --- | --- |
| Gate-first rule | `Ticket Approval` is illegal unless `execution_risk_ticket` exists. | `[proposed_v1_5_freeze]` |
| Ticket-existence rule | If `execution_risk_ticket = null`, then `ticket_approval` must also be `null`. | `[proposed_v1_5_freeze]` |
| Admission-before-ticket rule | `execution_risk_ticket` may exist only after non-red gate output plus valid gate approval plus satisfied M6 admission. | `[proposed_v1_5_freeze]` |
| Red-gate rule | `approve` and `downgrade` are not legal advancing actions when `overall_gate = red`. | `[proposed_v1_5_freeze]` |
| Null-ticket rule | If M6 did not or could not generate a ticket, the legal action set for ticket approval is empty. | `[proposed_v1_5_freeze]` |

#### Workflow transition table

| Current workflow point | Operator action | Canonical next state | Source category |
| --- | --- | --- | --- |
| M5 complete, no gate approval | none | `waiting_gate_approval` | `[proposed_v1_5_freeze]` |
| non-red gate | `approve` | `waiting_ticket_approval` if ticket approval absent; `ready_for_execution` only after later ticket approve | `[proposed_v1_5_freeze]` |
| non-red gate | `downgrade` | `waiting_ticket_approval` with starter-tier ticket if M6 admission succeeds | `[proposed_v1_5_freeze]` |
| any gate | `reject` | `rejected` | `[proposed_v1_5_freeze]` |
| red gate | none | Owner must choose between `waiting_gate_approval` audit-hold and immediate `rejected`; see owner decision below. | `[proposed_v1_5_freeze]` |
| red gate | `approve` or `downgrade` | `rejected`; no M6 ticket may be created; these are not legal advancing actions. | `[proposed_v1_5_freeze]` |
| existing pending ticket | `approve` | `ready_for_execution` | `[proposed_v1_5_freeze]` |
| existing pending ticket | `reject` | `rejected` | `[proposed_v1_5_freeze]` |

### E. Why this must be frozen now

- Approval-state binding is the workflow contract that operators actually touch, so if it remains ambiguous the v1.5 upgrade can produce correct modules but an incoherent workflow. `[proposed_v1_5_freeze]`
- If object existence and approval legality are not frozen now, the system can keep serializing logically impossible states such as `ticket_approval` without a ticket. `[proposed_v1_5_freeze]`
- If `red` gate semantics are not frozen now, M5 and M6 upgrade work can keep disagreeing about whether the workflow is waiting, rejected, or operator-overridable. `[proposed_v1_5_freeze]`

### F. Owner decision required

- Ratify that approvals are part of the formal workflow-state machine. `[proposed_v1_5_freeze]`
- Ratify whether `red` with no gate action should remain an audit-hold state (`waiting_gate_approval`) or should become immediate `rejected`. `[proposed_v1_5_freeze]`
- Ratify that `ticket_approval` is illegal when `execution_risk_ticket = null`. `[proposed_v1_5_freeze]`
- Ratify that `approve` and `downgrade` on a red gate are non-legal advancing inputs in the canonical contract. `[proposed_v1_5_freeze]`

### G. Upgrade impact

- Affected modules:
  - workflow engine
  - `M5`
  - `M6`
  - CLI / replay interface
  - acceptance expectations
  - audit consumers `[proposed_v1_5_freeze]`
- Blocks next-stage module upgrade: `Yes`. `[proposed_v1_5_freeze]`
- Backward compatibility impact:
  - status names can remain unchanged
  - approval object field names can remain unchanged
  - compatibility concern is mainly semantic, not lexical `[proposed_v1_5_freeze]`

### H. Rollback implication

- If owner rejects the strong object-existence binding rule, compatibility can temporarily preserve current loose serialization behavior, but that would knowingly keep impossible workflow combinations alive in the public output contract. `[proposed_v1_5_freeze]`
- If owner rejects the red-gate action restriction, approval semantics remain under-governed and will still block a clean P1/P2 workflow hardening effort. `[proposed_v1_5_freeze]`

---

## P0-5: fair_value Governance + Live Event Baseline

### A. Current v1 wording

- Current frozen docs explicitly preserve `fair_value_estimate` as a research-layer manual input. `[documented]`
- Current frozen docs explicitly say `fair_value_estimate` is not part of `EventOverride`. `[documented]`
- Current frozen docs explicitly restrict `EventOverride` to structured `event_*` bridging in live mode, with audit logging and TTL expiry. `[documented]`
- Current frozen docs explicitly state that live mode only allows `EventOverride` as the exception object. `[documented]`
- Current frozen docs do not yet publish a full governance contract for `fair_value_estimate / fair_value_proxy`, including owner, freshness, stale treatment, or binding scope. `[documented]`
- Current frozen docs do not yet freeze whether live event metadata absence should block, degrade, or continue under a neutral fallback contract. `[documented]`

### B. Current observed behavior

- Current implementation sources live `fair_value_estimate` from `manual_fair_value_estimate` and writes a note that it was sourced from manual research input. `[implementation_aligned_interpretation]`
- Current implementation uses `fair_value_estimate` inside:
  - `M1.5` regime gap logic
  - `M2` episode gap logic
  - `M3` watchlist gap logic `[implementation_aligned_interpretation]`
- Current implementation currently sets `fair_value_proxy = fair_value_estimate` in M3. `[implementation_aligned_interpretation]`
- Current replay sample output shows `fair_value_estimate = 1.0685` and `fair_value_proxy = 1.0685`. `[observed_in_runtime_output]`
- Current implementation uses live neutral event defaults when no event bridge is available:
  - `event_name = Live market snapshot`
  - `hours_to_event = 999.0`
  - `event_bias = 0.0` `[implementation_aligned_interpretation]`
- Current implementation logs that neutral live defaults are being used because no event-calendar bridge is wired and no `EventOverride` was provided. `[implementation_aligned_interpretation]`
- Current implementation allows `EventOverride` to bridge only event metadata and to write `override_log` entries. `[implementation_aligned_interpretation]`

### C. Current ambiguity / drift

- `missing freeze`: current frozen docs do not publish a governance contract for fair-value ownership, freshness, or refresh duty. `[implementation_aligned_interpretation]`
- `implementation extension`: current behavior already uses `fair_value_estimate` as a top-level research anchor and `fair_value_proxy` as a direct downstream pass-through, but this relationship is not yet formally frozen. `[implementation_aligned_interpretation]`
- `doc ambiguity`: current implementation uses neutral live event fallback, but current frozen docs do not yet formally classify it as tolerated degraded continue vs hard blocker. `[implementation_aligned_interpretation]`
- `missing freeze`: the role split of event proximity across M2, M5, and M6 is behaviorally visible but not yet frozen as one canonical cross-module contract. `[implementation_aligned_interpretation]`

### D. Proposed v1.5 freeze

- Canonical wording: `fair_value_estimate` is a manual research anchor and a required governed input in v1.5, not an optional helper. `[proposed_v1_5_freeze]`
- Canonical wording: `fair_value_proxy` is the governed downstream derivative of the current fair-value anchor; default equality with `fair_value_estimate` is allowed until a separate proxy model is formally ratified. `[proposed_v1_5_freeze]`
- Canonical wording: `live event missing` in v1.5 baseline is a `neutral fallback + degraded continue` condition, not a hard block, unless owner later ratifies a stronger live event bridge requirement. `[proposed_v1_5_freeze]`

#### Fair-value governance fields

| Governance field | Canonical meaning | Source category |
| --- | --- | --- |
| `owner` | The accountable research owner of the current fair-value anchor. | `[proposed_v1_5_freeze]` |
| `as_of` | The timestamp of the fair-value estimate used by the current run. | `[proposed_v1_5_freeze]` |
| `stale_after` | The freshness limit after which the fair-value anchor is no longer considered current without explicit refresh handling. | `[proposed_v1_5_freeze]` |
| `thesis_or_regime_binding` | A declaration of whether the fair value is bound to the current regime, current thesis window, or both. | `[proposed_v1_5_freeze]` |
| `refresh_required_flag` | Explicit signal that the current run is relying on a fair-value anchor that needs owner refresh. | `[proposed_v1_5_freeze]` |

#### Fair-value treatment policy

| Situation | Canonical treatment | Source category |
| --- | --- | --- |
| `fair_value_estimate missing` | Hard block before regime / episode / watchlist logic proceeds. | `[proposed_v1_5_freeze]` |
| `fair_value_estimate present and governed` | Normal continue. | `[proposed_v1_5_freeze]` |
| `fair_value_estimate present but stale or awaiting refresh` | Degraded continue only if governance metadata exists and `refresh_required_flag=true`; otherwise block. | `[proposed_v1_5_freeze]` |
| `fair_value_proxy` not separately modeled | Default to `fair_value_proxy = fair_value_estimate` and document that this is a governed passthrough, not an accidental equality. | `[proposed_v1_5_freeze]` |

#### Live event baseline policy

| Live event situation | Canonical treatment | Source category |
| --- | --- | --- |
| Live event metadata available from trusted bridge | Normal continue. | `[proposed_v1_5_freeze]` |
| Live event metadata unavailable and no override supplied | Neutral fallback and degraded continue. | `[proposed_v1_5_freeze]` |
| `EventOverride` supplied and valid | Apply structured event bridge and log it in `override_log`. | `[proposed_v1_5_freeze]` |
| `EventOverride` expired | Hard reject of the override; do not continue using the expired bridge. | `[proposed_v1_5_freeze]` |

#### EventOverride legal boundary

| Boundary rule | Canonical wording | Source category |
| --- | --- | --- |
| Mode scope | `EventOverride` is allowed only in live mode. | `[proposed_v1_5_freeze]` |
| Field scope | `EventOverride` may only bridge structured `event_*` fields. | `[proposed_v1_5_freeze]` |
| Market-data boundary | `EventOverride` may not bridge spot, OIS, yields, vol, bid, ask, last, or fair value. | `[proposed_v1_5_freeze]` |
| Audit boundary | `EventOverride` must create `override_log` evidence. | `[proposed_v1_5_freeze]` |
| TTL boundary | `EventOverride` must expire via `expires_at` and may not survive past expiry. | `[proposed_v1_5_freeze]` |

#### Event proximity role by module

| Module | Canonical role of event proximity | Source category |
| --- | --- | --- |
| `M2` | Episode trigger and invalidation context; not final ticket admission by itself. | `[proposed_v1_5_freeze]` |
| `M5` | Final gating input; `near` downgrades, `too_close` blocks. | `[proposed_v1_5_freeze]` |
| `M6` | Downstream ticket-shaping input only after admission; `too_close` should not arrive; `near` may reduce size or tighten event-handling rules. | `[proposed_v1_5_freeze]` |

### E. Why this must be frozen now

- Fair value is the anchor that makes `price_vs_signal_gap`, regime location, and episode meaning coherent, so under-governed fair value is a top-level semantic risk, not a local helper-field issue. `[proposed_v1_5_freeze]`
- If the system upgrades event activation without freezing the current live baseline first, the next version can end up arguing over whether neutral defaults are a bug, a feature, or an undocumented fallback. `[proposed_v1_5_freeze]`
- If `fair_value_proxy` vs `fair_value_estimate` is not frozen now, M3 and future model work can silently diverge from the owner-approved definition of mispricing. `[proposed_v1_5_freeze]`

### F. Owner decision required

- Ratify that `fair_value_estimate` is a required governed input, not merely a manual helper. `[proposed_v1_5_freeze]`
- Ratify the governance field set:
  - `owner`
  - `as_of`
  - `stale_after`
  - `thesis_or_regime_binding`
  - `refresh_required_flag` `[proposed_v1_5_freeze]`
- Ratify whether stale but governed fair value may continue in degraded mode or must hard block. `[proposed_v1_5_freeze]`
- Ratify that current v1.5 live event baseline is `neutral fallback + degraded continue`, not hard blocking. `[proposed_v1_5_freeze]`
- Ratify that `EventOverride` remains the only legal live exception object and may not touch fair value. `[proposed_v1_5_freeze]`

### G. Upgrade impact

- Affected modules:
  - `M0`
  - `M1.5`
  - `M2`
  - `M3`
  - `M4`
  - `M5`
  - `M6`
  - live adapters
  - acceptance docs `[proposed_v1_5_freeze]`
- Blocks next-stage module upgrade: `Yes`. `[proposed_v1_5_freeze]`
- Backward compatibility impact:
  - current manual fair-value sourcing can remain for v1.5
  - current event override shape can remain
  - compatibility concern is mainly governance clarity, not payload rename pressure `[proposed_v1_5_freeze]`

### H. Rollback implication

- If owner rejects fair-value governance as a top-level contract, the repo can preserve the current manual field behavior as a local implementation choice, but that would knowingly leave the system’s mispricing anchor under-governed before upgrade. `[proposed_v1_5_freeze]`
- If owner rejects neutral live fallback, the system would need a stricter future live event requirement before event-activation upgrade work could proceed cleanly. `[proposed_v1_5_freeze]`

---

## Cross-cutting risks

- The largest cross-cutting risk is not missing behavior; it is missing owner-ratified semantics for behavior that already exists. `[proposed_v1_5_freeze]`
- `EpisodeState`, M5 gate semantics, M6 admission, and approval-state binding all interact; freezing only one of them in isolation would still leave upgrade design unstable. `[proposed_v1_5_freeze]`
- Current workflow serialization already shows at least one contract anomaly:
  - `ticket_approval` may appear when no ticket exists `[observed_in_runtime_output]`
- Current live event behavior is clearly usable, but still only partially bridged; that is acceptable as a current-version baseline only if it is named explicitly as such. `[proposed_v1_5_freeze]`

## Blocking items before module upgrade

| Blocking item | Why it blocks upgrade | Source category |
| --- | --- | --- |
| P0-1 `M2 transition matrix` | It defines canonical episode semantics, legal reseed, and downstream ticketability. | `[proposed_v1_5_freeze]` |
| P0-2 `M5 blocker / downgrade matrix` | It defines whether the workflow stops, downgrades, or continues toward ticket generation. | `[proposed_v1_5_freeze]` |
| P0-3 `M6 admission matrix` | It defines when the system is even allowed to create an execution ticket. | `[proposed_v1_5_freeze]` |
| P0-4 `approval-state binding` | It defines the workflow contract that operators and audits actually observe. | `[proposed_v1_5_freeze]` |
| P0-5 `fair_value governance + live event baseline` | It defines the top-level anchor and current live event baseline that later upgrades would otherwise reinterpret. | `[proposed_v1_5_freeze]` |

## Owner decisions required

1. Ratify `EpisodeState / EpisodeSnapshot` as canonical, with `ThesisState` compatibility-only. `[proposed_v1_5_freeze]`
2. Ratify the M2 legal transition graph and the strict reseed rule for `EPISODE_EXHAUSTED -> active`. `[proposed_v1_5_freeze]`
3. Ratify the M5 hard-blocker list and the rule that `red` cannot be manually advanced. `[proposed_v1_5_freeze]`
4. Ratify the M6 minimum admission set, null-ticket matrix, and `pending_approval` as contract status. `[proposed_v1_5_freeze]`
5. Ratify whether red-gate no-action should remain `waiting_gate_approval` or become immediate `rejected`. `[proposed_v1_5_freeze]`
6. Ratify strict object-existence binding so `ticket_approval` cannot exist without a ticket. `[proposed_v1_5_freeze]`
7. Ratify `fair_value_estimate` as a required governed research anchor and accept the proposed governance metadata set. `[proposed_v1_5_freeze]`
8. Ratify `neutral fallback + degraded continue` as the formal v1.5 live event baseline until a stronger event bridge is frozen. `[proposed_v1_5_freeze]`

## Bottom Line

- The five P0 items are not implementation details; they are the owner-level control points that determine what the system means before any further upgrade work starts. `[proposed_v1_5_freeze]`
- The current system already behaves like a v1.5 workflow in these areas, but behavior alone is not enough; these five control points need explicit ratification before the next freeze phase. `[proposed_v1_5_freeze]`
