# SPEC_BASELINE_V1

Status: `draft_spec_baseline_from_docs_only`

## Scope Note

- This baseline was derived from documentation only.
- Implementation files were intentionally not used as evidence.
- The authoritative in-repo sources used here are:
  - `docs/PROJECT_BRIEF.md`
  - `docs/INTERFACE_CONTRACTS.md`
  - `docs/ACCEPTANCE_TESTS.md`
  - `docs/ENGINEERING_PLAYBOOK.md`
  - supporting frozen docs: `docs/architecture.md`, `docs/SSOT_v1.md`
  - supporting audit docs: `docs/audits/live_iv_mandatory_patch.md`, `docs/audits/lseg_ois_live_patch.md`
- No standalone `project_brief.pdf` or `acceptance_tests__short_eur_系统.pdf` was found in the repo at the time of writing. The corresponding frozen markdown docs were used as the spec baseline instead.

## Current-Version Framing

- The current frozen version is `v1.5`.
- The current spec already defines the system as `regime-aware thesis / event-driven execution`.
- So the answer to “事件层策略有没有启动” is: yes, `event-driven execution` is already active at the spec level.
- However, the live event layer is not yet fully auto-bridged. Current docs say live mode still falls back to neutral event defaults unless a valid `EventOverride` is supplied. This matters for the next version if you want to move to a stronger `event driven + 启动` design.

## Evidence Tags

- `PB` = `PROJECT_BRIEF`
- `IC` = `INTERFACE_CONTRACTS`
- `AT` = `ACCEPTANCE_TESTS`
- `EP` = `ENGINEERING_PLAYBOOK`
- `AR` = `architecture`
- `SSOT` = `SSOT_v1`
- `AU-IV` = `audits/live_iv_mandatory_patch`
- `AU-OIS` = `audits/lseg_ois_live_patch`

---

## M0 Data Adapter Layer

Evidence Base: `PB / IC / AT / EP / AR / AU-IV / AU-OIS`

### Module Goal

- Standardize research-layer and execution-layer inputs into one auditable market context.
- Explicitly preserve `signal_object != execution_object`.
- Produce research/execution provenance, freshness semantics, basis mapping, and live exception handling.

### In Scope

- Signal-side and execution-side object normalization.
- `signal_exec_basis` and `basis_deviation_flag`.
- Freshness handling and error-state semantics.
- Live-mode `EventOverride` admission and TTL control.
- Live-mode required-field admission checks, especially `EUR/USD implied vol`.
- Manual research-layer `fair_value_estimate` preservation as a manual field rather than a fake live market field.

### Out of Scope

- Driver generation.
- Regime judgement.
- Episode transitions.
- Watchlist scoring.
- Final timing or ticket generation.
- Any manual override of market data beyond the allowed `EventOverride`.

### Inputs

- `SignalSnapshot`
  - `signal_spot_eurusd`
  - OIS fields
  - EU/US curve fields
  - `eurusd_realized_vol`
  - `eurusd_iv`
  - `event_calendar`
  - `provenance`
  - `error_state`
- `ExecutionSnapshot`
  - `exec_symbol_front`
  - `exec_bid / exec_ask / exec_last`
  - `front_expiry`
  - `days_to_expiry`
  - `realtime_bars`
  - `provenance`
  - `error_state`
- Optional live-only `EventOverride`
- Manual research-layer `fair_value_estimate`

### Outputs

- A standardized market context that keeps:
  - `signal_object`
  - `execution_object`
  - `signal_exec_basis`
  - `basis_deviation_flag`
  - freshness semantics
  - provenance and blocking/degraded state

### Blocking Conditions

- Live mode with missing `eurusd_iv`.
- Live mode with missing `eurusd_iv` RIC configuration.
- Live mode with failed or unusable IV fetch.
- Expired `EventOverride`.
- Invalid `EventOverride` structure or unsupported override fields.
- Inputs that violate fixed object mapping or contract requirements.

### Degraded Conditions

- `fair_value_estimate` may remain a manual research-layer input.
- OIS / curve fields may be partially missing at the `SignalSnapshot` contract level, but not all missing.
- Current docs do not freeze a “normal degraded continue path” for live missing IV; that path is explicitly disallowed.

### Manual Inputs / Approval Points

- `EventOverride` is the only live-mode exception object allowed.
- `EventOverride` may only bridge `event_*` fields.
- `fair_value_estimate` remains a manual research-layer input.
- There is no approval point inside M0 itself.

### Required Logs

- `override_log`
- Blocking/degraded error semantics must be audit-safe and structured.
- Current docs do not define any other M0-specific minimum log name beyond override and structured auditability.

### Acceptance Requirements

- Must explicitly distinguish `signal_object` and `execution_object`.
- Must output `signal_exec_basis / basis_deviation_flag / freshness_flag`.
- Live mode must treat `EUR/USD implied vol` as required.
- Live + missing IV or missing IV RIC must block before normal research flow.
- `EventOverride` must be the only live exception and must never override market data.

### Upstream / Downstream Boundary

- Upstream:
  - LSEG delayed/live research inputs
  - IBKR realtime execution inputs
  - optional `EventOverride`
- Downstream:
  - `M1 Driver Pack`
  - all later modules via the standardized market context

---

## M1 Driver Pack

Evidence Base: `PB / IC / AT / EP / AR / SSOT / AU-IV / AU-OIS`

### Module Goal

- Convert the normalized research context into structured OIS, spread, curve, and volatility drivers.
- Produce a driver-level summary without issuing a trading conclusion.

### In Scope

- OIS slope and spread structure.
- EU/US curve confirmation logic.
- Volatility support / complacency signal.
- Driver strength summarization.

### Out of Scope

- Direct regime classification.
- Episode lifecycle decisions.
- Final gatekeeping.
- Ticket generation.
- Manual approvals.

### Inputs

- Normalized market context from M0.
- Research-layer OIS, curve, spread, spot, and volatility fields.

### Outputs

- `DriverPack`
  - OIS slope fields
  - curve and spread fields
  - `iv_complacency_flag`
  - driver component scores
  - `driver_snapshot_summary`
  - `driver_strength_score`

### Blocking Conditions

- Live missing IV must not enter M1 as a normal degraded path.
- Input contracts that make the driver pack non-constructible should already be blocked upstream by M0.

### Degraded Conditions

- Partial OIS / curve field absence is contractually allowed at the snapshot level, but current docs do not freeze a detailed degraded-driver rule table.
- No normal degraded-vol path is allowed for live missing IV.

### Manual Inputs / Approval Points

- No direct manual approval point.
- Any manual influence should already have entered upstream as allowed M0 inputs only.

### Required Logs

- No module-specific minimum log name is frozen in the playbook.
- `driver_snapshot_summary` is required as an auditable output summary.
- General structured auditability still applies.

### Acceptance Requirements

- Must cover OIS, spread, curve, and vol dimensions together.
- Must output `driver_snapshot_summary`.
- Live IV missing must not be treated as a normal degraded volatility path.

### Upstream / Downstream Boundary

- Upstream:
  - standardized market context from M0
- Downstream:
  - `M1.5 Regime Layer`
  - `M2 Episode State Machine`
  - indirectly all lower modules

---

## M1.5 Regime Layer

Evidence Base: `PB / IC / AT / EP / AR / SSOT`

### Module Goal

- Decide whether the higher-level macro environment remains favorable, neutral, or invalid for the short EUR thesis.

### In Scope

- Regime classification.
- Regime confidence and regime identity.
- Regime break conditions and summary reasoning.

### Out of Scope

- Realtime timing.
- Final execution gate.
- Ticketing.
- Rewriting the thesis from execution-layer price action.

### Inputs

- Research-driven context from M0.
- Driver evidence from M1.

### Outputs

- `RegimeDecision`
  - `regime_state`
  - `regime_confidence`
  - `regime_version_id`
  - `regime_start_time`
  - `regime_half_life_hint`
  - `regime_break_conditions`
  - `regime_refresh_reason`
  - `regime_summary_auto`

### Blocking Conditions

- No explicit module-level blocking rule is frozen beyond upstream contract validity.

### Degraded Conditions

- `neutral` is an explicit allowed regime result.
- Current docs do not define a special degraded regime mode beyond the normal three-state regime output.

### Manual Inputs / Approval Points

- No manual approval point inside M1.5.

### Required Logs

- `regime_change_log`

### Acceptance Requirements

- Output must be a `RegimeDecision`.
- Allowed states are only:
  - `short_eur_favorable`
  - `neutral`
  - `short_eur_invalid`
- Regime must remain research-layer only.
- M5/M6 must not overwrite it.

### Upstream / Downstream Boundary

- Upstream:
  - M0 standardized context
  - M1 driver pack
- Downstream:
  - M2 episode logic
  - M3 watchlist alignment
  - M4/M5/M6 as inherited higher-level state

---

## M2 Episode State Machine

Evidence Base: `PB / IC / AT / EP / AR / SSOT`

### Module Goal

- Represent the current tradable episode inside an existing regime.
- Decide whether a new tradeable window exists and what phase that episode is in.

### In Scope

- Episode state classification.
- Episode identity and expiry hint.
- Parent-regime linkage.
- Transition reason and reseed semantics.

### Out of Scope

- Long-horizon regime judgement.
- Watchlist scoring.
- Final gatekeeping or ticket issuance.
- Manual continuation of an exhausted episode.

### Inputs

- Current `RegimeDecision`.
- Driver context from M1.
- Prior episode context when present.
- Evidence that a new driver or new mispricing window exists.

### Outputs

- `EpisodeState`
  - `episode_state`
  - `episode_status`
  - `dominant_driver`
  - `dominant_driver_confidence`
  - `next_catalyst`
  - `episode_version_id`
  - `episode_expiry_hint`
  - `state_transition_reason`
  - `state_transition_log`
  - `episode_parent_regime_id`
  - `episode_reseed_eligible`
  - `episode_reseed_reason`
  - `override_applied`

### Blocking Conditions

- No explicit module-level blocking rule is frozen in the docs.
- If there is no active tradable window, the documented normal outcome is an inactive episode state rather than a runtime block.

### Degraded Conditions

- `EPISODE_IDLE` is a normal non-tradable outcome.
- `EPISODE_EXHAUSTED` is not equivalent to regime invalidation.
- Reseed is allowed only after exhaustion and only if a new qualifying window exists.

### Manual Inputs / Approval Points

- No manual approval point.
- Docs explicitly forbid manually “keeping alive” an old episode.

### Required Logs

- `episode_state_transition_log`
- `episode_reseed_log`

### Acceptance Requirements

- Must output:
  - `episode_version_id`
  - `episode_expiry_hint`
  - `episode_parent_regime_id`
  - `state_transition_reason`
- Must support legal reseed after `EPISODE_EXHAUSTED`.
- New episode creation must come from a new driver or new mispricing window.

### Upstream / Downstream Boundary

- Upstream:
  - M1 driver pack
  - M1.5 regime decision
- Downstream:
  - M3 watchlist
  - M4 research draft
  - M5/M6 through inherited episode state

---

## M3 Mispricing & Watchlist Engine

Evidence Base: `PB / IC / AT / EP / AR / SSOT`

### Module Goal

- Quantify the current mispricing window under the active regime and episode context.
- Turn mispricing into an auditable watchlist decision.

### In Scope

- `fair_value_proxy`
- `price_vs_signal_gap`
- `mispricing_score`
- watchlist status and decay
- regime/episode alignment semantics
- reseed-aware reopening of watchlist windows

### Out of Scope

- Regime classification.
- Final timing gate.
- Execution ticket issuance.
- Using low volatility as a standalone trigger.

### Inputs

- Regime context from M1.5.
- Episode context from M2.
- Mispricing-relevant research information.
- Volatility context as an enhancer only.

### Outputs

- `WatchlistDecision`
  - `fair_value_proxy`
  - `price_vs_signal_gap`
  - `mispricing_score`
  - `watchlist_status`
  - `watchlist_time_decay`
  - `regime_alignment_state`
  - `episode_alignment_state`
  - `window_generation_reason`
  - `window_decay_reason`
  - `window_reseed_flag`

### Blocking Conditions

- No explicit module-level blocking rule is frozen.
- `watchlist_status = off` is a documented normal outcome, not a runtime failure.

### Degraded Conditions

- Low volatility may only enhance an existing window.
- Low volatility may not create `high_priority` by itself.
- Watchlist closure does not imply `regime_state = short_eur_invalid`.

### Manual Inputs / Approval Points

- No direct manual approval point.

### Required Logs

- `watchlist_change_log`

### Acceptance Requirements

- Must output:
  - `fair_value_proxy`
  - `price_vs_signal_gap`
  - `mispricing_score`
  - `watchlist_status`
  - `window_generation_reason`
  - `window_decay_reason`
  - `window_reseed_flag`
- `watchlist_status = high_priority` must include `window_generation_reason`.
- Same regime may reopen watchlist windows, but only with a new reason.

### Upstream / Downstream Boundary

- Upstream:
  - M1.5 regime decision
  - M2 episode state
  - research-side mispricing context
- Downstream:
  - M4 research draft
  - M5 final gate inherits watchlist context

---

## M4 Research Risk Template

Evidence Base: `PB / IC / AT / AR / SSOT / AU-IV`

### Module Goal

- Create the research-layer pre-trade draft containing entry, invalidation, target, and validity logic.

### In Scope

- Research entry zone.
- Research-level invalidation and target.
- Separation of `research / episode / regime / event` invalidation logic.
- Ticket validity window and risk/reward estimate.

### Out of Scope

- Realtime timing.
- Final gatekeeping.
- Execution-only ticketing.
- Treating live missing IV as a low-confidence-but-allowed continuation path.

### Inputs

- Watchlist decision from M3.
- Regime and episode context from upstream modules.
- Research-layer volatility and fair-value context.

### Outputs

- `ResearchTicketDraft`
  - `research_entry_zone`
  - `research_invalidation`
  - `episode_invalidation`
  - `regime_invalidation`
  - `event_invalidation`
  - `research_soft_target`
  - `ticket_validity_window`
  - `research_rr_estimate`

### Blocking Conditions

- Live missing IV must already have blocked at M0 and must not continue into a normal M4 draft path.

### Degraded Conditions

- Current docs do not freeze a generic degraded M4 mode.
- The old live missing-IV low-confidence path is explicitly rejected by the current documentation baseline.

### Manual Inputs / Approval Points

- No direct manual approval point inside M4.
- Event metadata may still be bridged upstream by `EventOverride`, but not inside M4 itself.

### Required Logs

- `research_ticket_log`

### Acceptance Requirements

- Must output:
  - `research_entry_zone`
  - `research_invalidation`
  - `episode_invalidation`
  - `regime_invalidation`
  - `event_invalidation`
  - `research_soft_target`
  - `ticket_validity_window`
- Live IV missing must not produce a normal low-confidence draft.

### Upstream / Downstream Boundary

- Upstream:
  - M1.5 regime state
  - M2 episode state
  - M3 watchlist decision
- Downstream:
  - M5 final gatekeeping
  - M6 final ticket logic

---

## M5 Final Gatekeeping Engine

Evidence Base: `PB / IC / AT / EP / AR / SSOT`

### Module Goal

- Apply execution-layer realtime timing and gate color decisions without changing the higher-level thesis.

### In Scope

- Realtime timing using IBKR execution data.
- `red / amber / green` gate output.
- Suggested tier.
- Final gate note and live-vs-research deviation.

### Out of Scope

- Regime creation or regime overwrite.
- Research-layer thesis generation.
- Automatic execution.

### Inputs

- IBKR realtime execution data.
- Upstream regime, episode, watchlist, and research draft context.

### Outputs

- `GateDecision`
  - `ta_signal`
  - `price_action_signal`
  - `overall_gate`
  - `suggested_tier`
  - `final_gate_note_auto`
  - `live_vs_research_deviation`

### Blocking Conditions

- `regime_state = short_eur_invalid`
- Contract too close to expiry must block.
- Any condition that produces `overall_gate = red`

### Degraded Conditions

- `amber` is the documented degraded-but-still-considered timing state.
- Low volatility must not by itself produce `green`.

### Manual Inputs / Approval Points

- `Gate Approval`
  - `approve`
  - `downgrade`
  - `reject`

### Required Logs

- `gate_decision_log`

### Acceptance Requirements

- Must use IBKR realtime data.
- Must output:
  - `ta_signal`
  - `price_action_signal`
  - `overall_gate`
  - `suggested_tier`
  - `final_gate_note_auto`
- Must block when regime is invalid.
- Must remain a timing-only module.

### Upstream / Downstream Boundary

- Upstream:
  - M0 execution context
  - M1.5 regime
  - M2 episode
  - M3 watchlist
  - M4 research draft
- Downstream:
  - manual `Gate Approval`
  - M6 execution risk ticket

---

## M6 Execution Risk Ticket

Evidence Base: `PB / IC / AT / EP / AR / SSOT`

### Module Goal

- Produce the final executable risk ticket for the EUR futures front contract without placing orders automatically.

### In Scope

- Final entry / stop / target / invalidation / hold rules.
- Parent regime and episode linkage.
- Contract continuity and roll attention note.
- Re-entry governance after episode exhaustion.

### Out of Scope

- Automatic order placement.
- Automatic ticket extension.
- Automatic roll.
- Reopening an exhausted episode without a new episode.

### Inputs

- Upstream regime, episode, watchlist, research draft, and gate output.
- Final approved gate path.
- Execution-layer contract continuity context.

### Outputs

- `ExecutionRiskTicket`
  - `execution_symbol`
  - `parent_regime_id`
  - `episode_version_id`
  - `entry_zone_final`
  - `hard_stop_final`
  - `soft_target_final`
  - `position_tier`
  - `price_invalidation`
  - `episode_invalidation`
  - `regime_invalidation`
  - `event_invalidation`
  - `time_stop`
  - `event_hold_rule`
  - `pre_event_reduce_rule`
  - `post_event_add_rule`
  - `contract_continuity_note`
  - `roll_attention_flag`
  - `reentry_allowed_after_exhaustion`

### Blocking Conditions

- `overall_gate = red`
- Contract too close to expiry
- Missing expiry semantics that prevent final ticketing
- Any path that would imply automatic renew/roll or auto-ticketing outside the documented process

### Degraded Conditions

- Current docs do not freeze a separate degraded M6 mode beyond the gate/tier path inherited from M5.
- `contract_continuity_note` and `roll_attention_flag` are required continuity controls, not an auto-roll mechanism.

### Manual Inputs / Approval Points

- `Ticket Approval`
  - `approve`
  - `reject`

### Required Logs

- `ticket_generation_log`
- `contract_roll_attention_log`

### Acceptance Requirements

- Must output final `trade_ticket_final`.
- Must include:
  - `parent_regime_id`
  - `episode_version_id`
  - `contract_continuity_note`
  - `roll_attention_flag`
  - `reentry_allowed_after_exhaustion`
- Must never issue a ticket when `overall_gate = red`.
- Must not auto-renew or auto-roll.

### Upstream / Downstream Boundary

- Upstream:
  - M5 gate decision
  - approved gate path
  - upstream regime / episode / research chain
- Downstream:
  - manual `Ticket Approval`
  - human execution only

---

## Baseline Freeze Notes For Next Version

- The current spec is already `regime-aware thesis + event-driven execution`.
- The next version can therefore focus on strengthening the event layer rather than introducing it from zero.
- The biggest frozen current-version constraints relevant to the next step are:
  - live `EUR/USD implied vol` is mandatory
  - live OIS mappings are blocking inputs
  - live event metadata is not yet auto-bridged and still depends on neutral defaults or `EventOverride`
  - only `Gate Approval` and `Ticket Approval` remain as manual decision points
