# MODULE_SPEC_BASELINE_CURRENT

Status: `current_version_module_spec_portrait`

## Scope Note

- This file is a `current version` module portrait, not a new frozen spec. `[implementation_aligned_interpretation]`
- It distinguishes three layers on purpose:
  - current frozen docs say what
  - current Codex reconstructed baseline says what
  - current runtime output actually shows what
- It does not propose code changes. Upgrade actions are isolated in `MODULE_FREEZE_BEFORE_UPGRADE.md`. `[implementation_aligned_interpretation]`

## Evidence Base

- Documents used:
  - `docs/PROJECT_BRIEF.md`
  - `docs/INTERFACE_CONTRACTS.md`
  - `docs/ACCEPTANCE_TESTS.md`
  - `docs/ENGINEERING_PLAYBOOK.md`
  - `docs/architecture.md`
  - `docs/SSOT_v1.md` `[documented]`
- Implementation used only as observation evidence:
  - `short_eur_system/engine.py`
  - `short_eur_system/domain.py`
  - `short_eur_system/m0_data_adapter.py`
  - `short_eur_system/m1_event_driver.py`
  - `short_eur_system/m1_5_regime_layer.py`
  - `short_eur_system/m2_thesis_state_machine.py`
  - `short_eur_system/m3_mispricing_watchlist.py`
  - `short_eur_system/m4_research_risk_template.py`
  - `short_eur_system/m5_final_gatekeeping.py`
  - `short_eur_system/m6_execution_risk_ticket.py`
  - `short_eur_system/adapters/lseg_workspace.py`
  - `short_eur_system/config.py` `[implementation_aligned_interpretation]`
- Runtime evidence captured on `2026-03-16`:
  - replay, no approvals => `waiting_gate_approval`
  - replay, `--gate-action approve` => `waiting_ticket_approval`
  - replay, `--gate-action approve --ticket-action approve` => `ready_for_execution`
  - replay, `--gate-action reject` => `rejected` `[observed_in_runtime_output]`

## Source Category Legend

- `documented`: directly stated in frozen docs
- `inferred_from_docs`: derived by combining documented statements
- `observed_in_runtime_output`: directly seen in captured workflow output
- `implementation_aligned_interpretation`: current behavior reconstructed from implementation and tests
- `unresolved_gap`: not frozen clearly enough, or not directly observable yet

---

## M0 Data Adapter

### 1. Module Goal

- Frozen docs: standardize research-side and execution-side snapshots while preserving `signal_object != execution_object`. `[documented]`
- Codex current baseline: M0 is the canonical admission and normalization boundary for research, execution, provenance, basis, freshness, and live exception handling. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits a `market_context` object that already contains normalized research and execution snapshots plus basis, staleness, runtime mode, and assembly metadata. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: `signal_exec_basis`, `basis_deviation_flag`, freshness semantics, live `EventOverride`, and manual research-side `fair_value_estimate`. `[documented]`
- Out of scope: driver generation, regime, episode, watchlist, final gate, final ticket, and any manual market-data override outside `EventOverride`. `[documented]`
- Codex current baseline: live OIS / IV fetch admissibility is operationally part of the M0 boundary even when some checks happen inside the LSEG adapter before the canonical object is constructed. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: `SignalSnapshot`, `ExecutionSnapshot`, optional live `EventOverride`, and manual research-side `fair_value_estimate`. `[documented]`
- Codex current baseline: concrete runtime inputs are `LSEGResearchSnapshot` and `IBKRExecutionSnapshot`; both carry `source_tag`, `data_mode`, and `fetch_log`; live research also depends on configured OIS/IV RICs and optional `EventOverride`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `research_snapshot`, `execution_snapshot`, `fetch_log`, `event_override`, and `override_log` under `market_context`. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: standardized context must expose `signal_object`, `execution_object`, `signal_exec_basis`, `basis_deviation_flag`, provenance, and freshness semantics. `[documented]`
- Codex current baseline: `CanonicalMarketContext` currently also carries `basis_threshold`, `research_stale`, `execution_stale`, `research_latency_minutes`, `execution_latency_seconds`, `runtime_mode`, and `snapshot_assembly_log`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all of the above fields under `market_context`, including `runtime_mode="replay"` and a populated `snapshot_assembly_log`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: live mode must treat missing `EUR/USD implied vol` as blocking and must restrict live exceptions to `EventOverride`. `[documented]`
- Codex current baseline: M0 computes basis from `execution mid - research spot`, sets staleness from configurable latency thresholds, and labels the run as `live`, `replay`, or `mixed`. `[implementation_aligned_interpretation]`
- Runtime manifestation: the captured replay output shows `signal_exec_basis=0.00105`, `basis_deviation_flag=false`, `research_stale=false`, `execution_stale=false`, and `runtime_mode="replay"`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: live missing IV, invalid / expired `EventOverride`, and live IV fetch failure must block. `[documented]`
- Codex current baseline: live missing OIS RICs, live OIS fetch failure, live IV RIC missing, live IV fetch failure, and live IV empty-source conditions are all operational blockers before normal research flow. `[implementation_aligned_interpretation]`
- Current runtime evidence: no blocking path was triggered in the captured replay run; blocker behavior is evidenced by live-adapter and CLI validation logic rather than by the sampled replay output. `[unresolved_gap]`

### 7. Degraded Conditions

- Frozen docs: `fair_value_estimate` may remain manual, but live missing IV is explicitly not a degraded path. `[documented]`
- Codex current baseline: basis deviation is treated as downstream caution rather than M0 blocking; replay mode can still carry incomplete research semantics upstream when live-only blockers are not in force. `[implementation_aligned_interpretation]`
- Current runtime evidence: the positive replay sample did not hit a degraded M0 path; degraded M0 semantics remain mostly evidenced by acceptance fixtures rather than by the captured positive runtime output. `[unresolved_gap]`

### 8. Manual Inputs / Approval Points

- Frozen docs: only `EventOverride` is allowed as a live exception object; `fair_value_estimate` remains a manual research input. `[documented]`
- Codex current baseline: live `fair_value_estimate` is currently sourced from config as a manual research input, not from a live market field. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `event_override=null`, `override_log=[]`, and a carried `fair_value_estimate` value in the research snapshot. `[observed_in_runtime_output]`

### 9. Audit / Logs Required

- Frozen docs: `override_log` is mandatory for event overrides; audit-safe structured logging is required. `[documented]`
- Codex current baseline: current runtime artifacts also include `fetch_log`, `snapshot_assembly_log`, and structured `WorkflowRuntimeError` payloads. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output contains `fetch_log` on both snapshots and `snapshot_assembly_log` on `market_context`. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: `runtime_mode`, `snapshot_assembly_log`, and structured runtime-error payloads exist in current behavior but are not fully frozen in the core spec docs. `[implementation_aligned_interpretation]`
- `missing freeze`: live OIS blocker semantics are real in current behavior but are only partially frozen through audit patch documents and not fully elevated into the core interface contract. `[implementation_aligned_interpretation]`

### 11. Risks

- The current spec does not fully freeze the provenance / error contract, so operational observability could drift silently between versions. `[unresolved_gap]`
- `fair_value_estimate` is frozen as manual input, but its live sourcing mode is not fully governed. `[unresolved_gap]`
- Neutral live event defaults can be mistaken for true event-activation logic if the boundary is not restated during upgrade work. `[implementation_aligned_interpretation]`

### 12. Must Freeze Before Upgrade

- Freeze the M0 provenance / error contract as a first-class interface, not just an implementation detail. `[implementation_aligned_interpretation]`
- Freeze whether live OIS blockers belong to the canonical M0 contract or to an upstream adapter precondition. `[implementation_aligned_interpretation]`
- Freeze the governance of live `fair_value_estimate` sourcing. `[unresolved_gap]`

### 13. Acceptance Evidence Needed

- A live-path acceptance case showing successful M0 assembly with configured OIS / IV sources. `[unresolved_gap]`
- A live-path blocker case for missing OIS and missing IV with structured error payloads. `[implementation_aligned_interpretation]`
- An override acceptance case showing expired override rejection and `override_log` emission. `[implementation_aligned_interpretation]`

---

## M1 Driver Pack

### 1. Module Goal

- Frozen docs: structure OIS, spread, curve, and vol into a driver pack without directly making a trade conclusion. `[documented]`
- Codex current baseline: M1 is the research-side signal-compression layer feeding regime and episode logic. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits `event_driver_pack` with slope, spread, curve, vol, summary, score, event-window, and reasons. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: OIS slopes, EU/US spread structure, curve confirmation, IV complacency, and a combined driver-strength summary. `[documented]`
- Out of scope: regime state, episode state, final timing, or approvals. `[documented]`
- Codex current baseline: M1 also propagates event-window activity from research-side event metadata. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M1 consumes normalized research-side fields from M0. `[documented]`
- Codex current baseline: current M1 takes `CanonicalMarketContext` and reads OIS changes, curve yields, realized vol, implied vol, `hours_to_event`, and research staleness flags. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all driver inputs flowing from `market_context.research_snapshot` into `event_driver_pack`. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: `DriverPack` must expose OIS, spread, curve, vol, `driver_snapshot_summary`, and `driver_strength_score`. `[documented]`
- Codex current baseline: current output also includes `event_name`, `event_window_active`, and a structured `reasons` tuple. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `driver_snapshot_summary`, `driver_strength_score=1.0`, `event_window_active=true`, and populated reasons. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: M1 must combine OIS, spread, curve, and vol; low vol can support but must not substitute for a thesis. `[documented]`
- Codex current baseline: M1 currently scores front-end policy, curve confirmation, long-end relative growth, and volatility complacency using config thresholds and a weighted score. `[implementation_aligned_interpretation]`
- Runtime manifestation: the sample replay produces `front_end_policy_driver=1.0`, `curve_confirmation_driver=1.0`, `long_end_relative_growth_driver=1.0`, `volatility_complacency_driver=1.0`, and `driver_strength_score=1.0`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: live missing IV must not be treated as normal degraded driver generation. `[documented]`
- Codex current baseline: current M1 explicitly raises blocking runtime error if `data_mode="live"` and IV is missing at the M1 boundary. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured replay output did not hit this blocker. `[unresolved_gap]`

### 7. Degraded Conditions

- Frozen docs: no normal live degraded-vol path is allowed when IV is missing. `[documented]`
- Codex current baseline: replay mode still allows missing IV and uses a neutral volatility component (`0.5`) for regression continuity; stale research adds degraded wording to the summary. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured positive replay did not hit replay missing-IV degradation, so this behavior is reconstructed from current implementation and regression tests rather than from the sampled output. `[unresolved_gap]`

### 8. Manual Inputs / Approval Points

- Frozen docs: no manual approval lives inside M1. `[documented]`
- Codex current baseline: M1 only inherits upstream manual influence through already-admitted research fields and optional M0 event overrides. `[implementation_aligned_interpretation]`

### 9. Audit / Logs Required

- Frozen docs: `driver_snapshot_summary` is required. `[documented]`
- Codex current baseline: current behavior also preserves structured driver reasons inside stage snapshots. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `driver_snapshot_summary` and a `reasons` array under `event_driver_pack`. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: current weighting logic, event-window flagging, and detailed reason text are more explicit than the frozen docs. `[implementation_aligned_interpretation]`
- `missing freeze`: the replay-vs-live IV split is real behavior but is not fully frozen in the core spec text. `[implementation_aligned_interpretation]`

### 11. Risks

- Driver thresholds and weights can drift operationally without obvious document-level change control. `[unresolved_gap]`
- The replay degraded-vol rule may be forgotten during upgrade work because the frozen docs emphasize live semantics. `[implementation_aligned_interpretation]`

### 12. Must Freeze Before Upgrade

- Freeze whether M1 scoring weights remain implementation-owned or become spec-owned. `[unresolved_gap]`
- Freeze the replay-vs-live IV asymmetry explicitly. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- A live blocking case for missing IV at M1 boundary. `[implementation_aligned_interpretation]`
- A replay degraded-vol case with missing IV producing a neutral volatility path. `[implementation_aligned_interpretation]`
- A stale-research case confirming degraded summary wording. `[unresolved_gap]`

---

## M1.5 Regime Layer

### 1. Module Goal

- Frozen docs: M1.5 exists as a formal module and outputs `RegimeDecision` answering whether the higher-level short EUR regime still holds. `[documented]`
- Codex current baseline: M1.5 is formally present in the current version and is not just a naming convention; it is the regime owner between M1 and M2. `[implementation_aligned_interpretation]`
- Runtime manifestation: the replay workflow emits a distinct `regime_decision` object and a distinct `M1.5 Regime Layer` stage snapshot. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: regime classification, regime confidence, versioning, half-life hint, break conditions, and refresh reason. `[documented]`
- Out of scope: realtime timing, gatekeeping, and final ticketing. `[documented]`
- Codex current baseline: the module also owns rollback semantics when `enable_regime_layer=false`. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M1.5 must be driven only by research-layer data. `[documented]`
- Codex current baseline: the module currently consumes `CanonicalMarketContext` and `EventDriverPack`, but does not read execution timing fields when determining regime state. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows regime fields traceable to research-side drivers and no execution-only gate fields inside `regime_decision`. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: `RegimeDecision` must include `regime_state`, confidence, version id, start time, half-life, break conditions, refresh reason, and summary. `[documented]`
- Codex current baseline: current output also includes a `regime_change_log` and `previous_regime_state`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `regime_state="short_eur_favorable"`, versioning fields, break conditions, refresh reason, summary, and `regime_change_log`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: allowed regime values are `short_eur_favorable`, `neutral`, and `short_eur_invalid`; M5/M6 must not overwrite them. `[documented]`
- Codex current baseline: the current regime score blends policy, curve, macro, and FX-location components; invalidation can come from adverse event bias plus weak policy / macro or from low confidence plus adverse price gap. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample resolves to `short_eur_favorable` with `regime_confidence=1.0`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: no dedicated M1.5 blocker is spelled out; the module assumes upstream admission has already happened. `[inferred_from_docs]`
- Codex current baseline: current M1.5 does not raise its own runtime blocker; it always resolves to one of the allowed regime states. `[implementation_aligned_interpretation]`

### 7. Degraded Conditions

- Frozen docs: `neutral` is a legal non-favorable regime state, not a processing failure. `[documented]`
- Codex current baseline: disabling the regime layer is currently treated as a rollback / fallback path to the older event-driven regime-favorable assumption, not as a runtime error. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured replay output did not exercise the disabled-regime fallback path. `[unresolved_gap]`

### 8. Manual Inputs / Approval Points

- Frozen docs: there is no manual approval point inside M1.5. `[documented]`
- Codex current baseline: the only manual influence is upstream research/event input, not a separate regime override. `[implementation_aligned_interpretation]`

### 9. Audit / Logs Required

- Frozen docs: `regime_change_log` is part of the minimum log set. `[documented]`
- Codex current baseline: stage snapshots now capture the whole `RegimeDecision` object in addition to its internal change log. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `regime_change_log` and an `M1.5 Regime Layer` audit stage. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: scoring thresholds and fallback behavior under `enable_regime_layer=false` are more explicit than the frozen docs. `[implementation_aligned_interpretation]`
- `doc ambiguity`: the frozen docs confirm M1.5 exists, but they do not freeze how much of the scoring table is normative versus implementation-owned. `[implementation_aligned_interpretation]`

### 11. Risks

- Upgrade work could accidentally treat M1.5 as optional or removable even though it is formally present in the current version. `[implementation_aligned_interpretation]`
- Threshold changes could shift regime output meaning without visible spec change. `[unresolved_gap]`

### 12. Must Freeze Before Upgrade

- Freeze the normative status of M1.5 as a formal module in the next version. `[implementation_aligned_interpretation]`
- Freeze whether `enable_regime_layer=false` remains a supported rollback path and what exact semantics it implies. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- A neutral-regime runtime case. `[unresolved_gap]`
- An invalid-regime runtime case. `[unresolved_gap]`
- A disabled-regime-layer rollback acceptance case. `[unresolved_gap]`

---

## M2 State / Episode

### 1. Module Goal

- Frozen docs: M2 must output `EpisodeState` representing the current tradable window under the active regime. `[documented]`
- Codex current baseline: the canonical current subject is `EpisodeState`; `ThesisState` exists only as a backward-compatibility alias in implementation, not as the primary current contract. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits `episode_snapshot` and `episode_state`; no runtime field is named `thesis_state`. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: one episode under one regime, episode versioning, expiry hint, state transition reason, and legal reseed after exhaustion. `[documented]`
- Out of scope: higher-level macro regime ownership, final gatekeeping, and final ticketing. `[documented]`
- Codex current baseline: M2 is also the place where previous-state continuity is reconciled against the currently inferred state. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M2 takes upstream regime and driver context and may consider prior episode context. `[inferred_from_docs]`
- Codex current baseline: current M2 consumes `CanonicalMarketContext`, `EventDriverPack`, `RegimeDecision`, and optional `previous_state`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `previous_state=null` and an emitted `episode_snapshot`; the CLI also accepts `previous_state` as an input concept. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: required outputs include `episode_state`, `episode_status`, `episode_version_id`, `episode_expiry_hint`, `episode_parent_regime_id`, `state_transition_reason`, and reseed fields. `[documented]`
- Codex current baseline: current `EpisodeSnapshot` also includes `dominant_driver`, `dominant_driver_confidence`, `next_catalyst`, `state_transition_log`, `override_applied`, and `previous_state`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all of these fields under `episode_snapshot`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: neutral regime does not imply tradable episode; `EPISODE_EXHAUSTED != regime invalid`; exhausted episodes may reseed under the same regime. `[documented]`
- Codex current baseline: current M2 infers episode state from invalidation evidence, exhaustion evidence, mispricing size, driver strength, event-window status, and then applies an explicit transition matrix. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample emits `episode_state="MISPRICING_WINDOW"` with a state-transition reason tied to aligned drivers and a material price-vs-signal gap. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: M2 is specified as a state emitter, not as a blocking module. `[inferred_from_docs]`
- Codex current baseline: current M2 does not block; it resolves into non-tradable states such as `EPISODE_IDLE`, `EPISODE_EXHAUSTED`, or `EPISODE_INVALIDATED` instead. `[implementation_aligned_interpretation]`

### 7. Degraded Conditions

- Frozen docs: exhausted and invalidated episodes are legal states, not processing failures. `[documented]`
- Codex current baseline: current M2 treats `EPISODE_IDLE`, `EPISODE_EXHAUSTED`, and `EPISODE_INVALIDATED` as normal non-ticketable states, and treats reseed as a normal branch under the same regime. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured positive replay did not hit exhaustion or invalidation paths; reseed is evidenced by current tests rather than the sampled runtime output. `[unresolved_gap]`

### 8. Manual Inputs / Approval Points

- Frozen docs: no manual approval lives inside M2. `[documented]`
- Codex current baseline: `previous_state` is currently a manual or replay-time input that directly influences state transition handling. `[implementation_aligned_interpretation]`

### 9. Audit / Logs Required

- Frozen docs: minimum logs imply `episode_state_transition_log` and `episode_reseed_log`. `[documented]`
- Codex current baseline: current behavior provides `state_transition_log`, `episode_reseed_eligible`, and `episode_reseed_reason`, but not a separately named `episode_reseed_log` object. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `state_transition_log` inside `episode_snapshot`. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: the codebase preserves `ThesisState`, `ThesisSnapshot`, and `ThesisStateMachine` as aliases to `EpisodeState`, `EpisodeSnapshot`, and `EpisodeStateMachine`. `[implementation_aligned_interpretation]`
- `doc ambiguity`: frozen docs clearly prefer `EpisodeState`, but do not explicitly retire the older `ThesisState` naming family. `[implementation_aligned_interpretation]`
- `missing freeze`: the full transition matrix, invalidation precedence, and reseed rules are more fully defined in current behavior than in current frozen docs. `[implementation_aligned_interpretation]`

### 11. Risks

- Naming confusion between `EpisodeState` and `ThesisState` can create upgrade mistakes in interfaces and docs. `[implementation_aligned_interpretation]`
- Transition semantics are stable in code but not fully ratified in spec, which makes “refactor but preserve behavior” work risky. `[unresolved_gap]`

### 12. Must Freeze Before Upgrade

- Freeze `EpisodeState` as the canonical naming surface and explicitly demote `ThesisState` to compatibility alias status if that is the intended rule. `[implementation_aligned_interpretation]`
- Freeze the current M2 transition matrix, invalidation triggers, and reseed conditions. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- Runtime evidence for `EPISODE_EXHAUSTED`, `EPISODE_INVALIDATED`, and `EPISODE_IDLE`. `[unresolved_gap]`
- A direct runtime reseed case showing a new `episode_version_id`. `[implementation_aligned_interpretation]`
- A compatibility acceptance note clarifying whether legacy CLI names remain supported intentionally. `[implementation_aligned_interpretation]`

---

## M3 Mispricing & Watchlist

### 1. Module Goal

- Frozen docs: M3 quantifies the regime-aware mispricing window and watchlist status. `[documented]`
- Codex current baseline: M3 is the first place where regime state, episode state, divergence, and IV context are fused into an actionable watchlist classification. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits `watchlist_item` with fair-value proxy, gap, score, helper states, watchlist status, and window reasons. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: `fair_value_proxy`, `price_vs_signal_gap`, `mispricing_score`, watchlist status, time decay, and window reopen / reseed semantics. `[documented]`
- Out of scope: final gatekeeping, final ticketing, or rewriting the parent regime. `[documented]`
- Codex current baseline: M3 also derives `entry_reference_zone_research`, which is then consumed by M4. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M3 depends on upstream regime / episode and research-side mispricing context. `[inferred_from_docs]`
- Codex current baseline: current inputs are `CanonicalMarketContext`, `EventDriverPack`, `RegimeDecision`, and `EpisodeSnapshot`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `watchlist_item` values clearly derived from `fair_value_estimate`, `eurusd_spot`, regime state, episode state, and IV context. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: required outputs include `fair_value_proxy`, `price_vs_signal_gap`, `mispricing_score`, `watchlist_status`, `window_generation_reason`, `window_decay_reason`, and `window_reseed_flag`. `[documented]`
- Codex current baseline: current output also includes `entry_reference_zone_research`, `watchlist_note_auto`, `regime_alignment_state`, `episode_alignment_state`, `divergence_state`, `iv_state`, and explanatory reasons. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all these extra helper fields under `watchlist_item`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: low volatility can only enhance an existing window, not originate `high_priority`; watchlist off does not imply regime invalid. `[documented]`
- Codex current baseline: current M3 classifies regime alignment, episode alignment, divergence, and IV state, builds a weighted `mispricing_score`, then applies a concrete watchlist matrix and decay / exit rules. `[implementation_aligned_interpretation]`
- Runtime manifestation: in the positive replay sample, `fair_value_proxy=1.0685`, `price_vs_signal_gap=0.0135`, `mispricing_score≈1.0`, `divergence_state="large"`, `iv_state="support"`, and `watchlist_status="high_priority"`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: live missing IV must not flow through normal live research logic. `[documented]`
- Codex current baseline: current M3 explicitly blocks on live missing IV before classifying IV semantics. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured replay output did not hit this blocker. `[unresolved_gap]`

### 7. Degraded Conditions

- Frozen docs: watchlist off / on / high-priority are normal output states, not system errors. `[documented]`
- Codex current baseline: replay missing IV yields `iv_state="neutral"` rather than blocking, and basis deviation only creates a downstream caution note. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured positive replay only shows the high-priority path; replay missing-IV degradation was not directly observed in the sampled runtime output. `[unresolved_gap]`

### 8. Manual Inputs / Approval Points

- Frozen docs: there is no manual approval point inside M3. `[documented]`
- Codex current baseline: current M3 inherits manual influence only through upstream research fields, especially `fair_value_estimate` and optional event metadata override. `[implementation_aligned_interpretation]`

### 9. Audit / Logs Required

- Frozen docs: the playbook expects `watchlist_change_log` as part of the minimum log set. `[documented]`
- Codex current baseline: current behavior records the whole M3 artifact in stage snapshots and provides `watchlist_note_auto`, window reasons, and reasons, but does not emit a separately named `watchlist_change_log` object. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows stage-snapshot content and `watchlist_note_auto`, but not a dedicated `watchlist_change_log`. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: helper states and `entry_reference_zone_research` exist in current behavior but are not fully frozen in the base docs. `[implementation_aligned_interpretation]`
- `doc ambiguity`: frozen docs require `fair_value_proxy` but do not freeze how it is governed relative to `fair_value_estimate`. `[implementation_aligned_interpretation]`
- `missing freeze`: the current watchlist decision matrix is more concrete in implementation than in the frozen rule appendix. `[implementation_aligned_interpretation]`
- `spec drift`: the minimum-log wording expects a named `watchlist_change_log`, while current runtime evidence exposes stage snapshots instead. `[implementation_aligned_interpretation]`

### 11. Risks

- `fair_value_proxy` governance is easy to misread because current behavior is effectively `fair_value_proxy = fair_value_estimate`, but that equivalence is not frozen clearly. `[unresolved_gap]`
- Helper-state fields may become accidental API without being explicitly frozen. `[implementation_aligned_interpretation]`

### 12. Must Freeze Before Upgrade

- Freeze whether `fair_value_proxy` is defined as a direct passthrough from `fair_value_estimate` or as a separate modeled object. `[implementation_aligned_interpretation]`
- Freeze the full watchlist matrix and decide whether helper-state fields are contract or implementation detail. `[implementation_aligned_interpretation]`
- Freeze the expected watchlist audit shape. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- A replay missing-IV watchlist case showing `iv_state="neutral"`. `[implementation_aligned_interpretation]`
- A watchlist-off but regime-still-valid case. `[unresolved_gap]`
- A reseed case with `window_reseed_flag=true` and a new window-generation reason. `[implementation_aligned_interpretation]`

---

## M4 Research Risk Template

### 1. Module Goal

- Frozen docs: M4 generates a research-layer pre-trade template with entry, invalidation, and target framing. `[documented]`
- Codex current baseline: M4 is the research-to-execution handoff draft, but it is still explicitly not the final futures ticket. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits `research_risk_template` with entry zone, invalidation stack, soft target, validity window, RR estimate, and draft metadata. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: `research_entry_zone`, `research_invalidation`, `episode_invalidation`, `regime_invalidation`, `event_invalidation`, `research_soft_target`, and `ticket_validity_window`. `[documented]`
- Out of scope: realtime gatekeeping, final execution-specific entry overlap logic, and final manual approval. `[documented]`
- Codex current baseline: M4 also decides current draft validity and confidence tier for downstream gate/ticket admission. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M4 depends on upstream watchlist and regime / episode context. `[inferred_from_docs]`
- Codex current baseline: current inputs are `CanonicalMarketContext`, `WatchlistItem`, `RegimeDecision`, and `EpisodeSnapshot`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `research_risk_template` aligned to the M3 reference zone and M2/M1.5 invalidation hierarchy. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: the required research ticket fields are the core research entry / invalidation / target / validity set. `[documented]`
- Codex current baseline: current output also contains `research_invalidation_price`, `research_rr_estimate`, `event_risk_note`, `draft_confidence`, `is_valid`, and notes. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all of these fields under `research_risk_template`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: M4 must clearly distinguish `research / episode / regime / event` invalidation logic. `[documented]`
- Codex current baseline: current M4 computes stop and target from realized-vol-based daily sigma, derives a validity window from episode expiry and default ticket-validity cap, and marks the draft valid only when regime / episode / watchlist remain ticketable. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample produces `draft_confidence="high"` and `is_valid=true` with a validity window ending at the episode expiry hint. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: live missing IV must block before M4 can generate a normal research draft. `[documented]`
- Codex current baseline: current M4 explicitly blocks on live missing IV at the M4 boundary as a defense-in-depth rule. `[implementation_aligned_interpretation]`
- Current runtime evidence: the sampled replay output did not hit this blocker. `[unresolved_gap]`

### 7. Degraded Conditions

- Frozen docs: live missing IV must not degrade to a low-confidence draft. `[documented]`
- Codex current baseline: replay missing IV can still produce a low-confidence draft; `watchlist_status="on"` also lowers confidence; invalid upstream state can produce `is_valid=false` instead of a blocker. `[implementation_aligned_interpretation]`
- Current runtime evidence: the captured positive replay only shows a valid high-confidence draft. `[observed_in_runtime_output]`

### 8. Manual Inputs / Approval Points

- Frozen docs: there is no manual approval point in M4. `[documented]`
- Codex current baseline: M4 inherits manual influence through upstream fair value and event metadata only. `[implementation_aligned_interpretation]`

### 9. Audit / Logs Required

- Frozen docs: the playbook expects a `research_ticket_log`. `[documented]`
- Codex current baseline: current behavior persists the entire M4 artifact in stage snapshots and adds note fields, but does not emit a separately named `research_ticket_log`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows the M4 stage artifact and notes, not a dedicated `research_ticket_log`. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: `draft_confidence`, `is_valid`, `research_invalidation_price`, and notes exist in current behavior beyond the frozen minimum contract. `[implementation_aligned_interpretation]`
- `missing freeze`: replay degraded-confidence behavior exists but is not clearly frozen in the base docs. `[implementation_aligned_interpretation]`
- `spec drift`: the documented named-log expectation is not mirrored one-for-one by current runtime log naming. `[implementation_aligned_interpretation]`

### 11. Risks

- Upgrade work could break downstream behavior by changing `is_valid` semantics without realizing M5/M6 depend on it. `[implementation_aligned_interpretation]`
- Confidence-tier semantics are currently behavioral but not frozen. `[unresolved_gap]`

### 12. Must Freeze Before Upgrade

- Freeze whether `draft_confidence` and `is_valid` are first-class contract fields. `[implementation_aligned_interpretation]`
- Freeze the allowed replay degraded path versus live blocked path. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- A replay missing-IV case showing low-confidence but non-blocking draft generation. `[implementation_aligned_interpretation]`
- An invalid-draft case that still reaches M5 but cannot reach M6. `[unresolved_gap]`
- A live blocker case at M4 boundary for missing IV. `[implementation_aligned_interpretation]`

---

## M5 Final Gatekeeping

### 1. Module Goal

- Frozen docs: M5 performs final realtime timing gatekeeping using IBKR realtime data without rewriting regime thesis. `[documented]`
- Codex current baseline: M5 is the last automated timing / quality screen before manual gate approval and possible M6 ticket generation. `[implementation_aligned_interpretation]`
- Runtime manifestation: the workflow emits `gatekeeping_decision` and then stops at `waiting_gate_approval` unless a manual gate action is provided. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: realtime timing, execution-vs-research deviation, event proximity, expiry proximity, and gate color / suggested tier. `[documented]`
- Out of scope: creating new regime thesis, rewriting `regime_state`, or automatically executing orders. `[documented]`
- Codex current baseline: M5 also effectively validates execution quality and ticket-admission readiness, not only “chart timing” in a narrow sense. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M5 must use IBKR realtime execution data and downstream research draft context. `[documented]`
- Codex current baseline: current M5 consumes `CanonicalMarketContext`, `RegimeDecision`, `EpisodeSnapshot`, `WatchlistItem`, and `ResearchRiskTemplate`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows `gatekeeping_decision` built from execution price, VWAP, bar shape, research entry zone, event timing, expiry, and regime / episode state. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: required outputs are `ta_signal`, `price_action_signal`, `overall_gate`, `suggested_tier`, `final_gate_note_auto`, and `live_vs_research_deviation`. `[documented]`
- Codex current baseline: current output also includes `gate_downgrade_rule_result`, `event_proximity_rule_result`, `gate_conflict_flag`, trend / deviation / event / expiry states, `reasons`, and `manual_gate_required=true`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all of these fields under `gatekeeping_decision`. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: M5 may gate timing but may not create new regime thesis; invalid regime must block; low vol alone cannot create `green`. `[documented]`
- Codex current baseline: current M5 derives trend support from `last`, `VWAP`, and bar shape, derives deviation from overlap with research entry zone, classifies event / expiry proximity, and then applies a rule table plus extra hard blockers and downgrade rules. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample yields `ta_signal="support"`, `price_action_signal="support"`, `overall_gate="amber"`, `suggested_tier="starter"`, and `event_proximity_state="near"`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: invalid regime and too-close expiry must block; red gate must prevent ticketing. `[documented]`
- Codex current baseline: current M5 hard-blocks `regime_invalid`, `watchlist_off`, invalid research draft, missing `days_to_expiry`, missing `exec_last`, `execution_stale`, `event_too_close`, `contract_too_close`, and `spread_too_wide`. `[implementation_aligned_interpretation]`
- Runtime manifestation: in the captured gate-reject replay, the workflow ends `rejected` before M6 despite a non-red gate; in current acceptance fixtures, red gate also blocks M6 entirely. `[observed_in_runtime_output]`

### 7. Degraded Conditions

- Frozen docs: amber / green are legal non-blocking outcomes; low vol alone must not force green. `[documented]`
- Codex current baseline: current M5 downgrades on medium deviation, event near, expiry near, basis deviation, and neutral regime cap; large deviation becomes red rather than degraded amber. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample is a degraded-but-allowed case, because event proximity is `near`, resulting in `overall_gate="amber"` instead of green. `[observed_in_runtime_output]`

### 8. Manual Inputs / Approval Points

- Frozen docs: `Gate Approval` is a formal manual decision point with `approve / downgrade / reject`. `[documented]`
- Codex current baseline: current workflow binds Gate Approval directly to M6 entry; no gate approval means `WAITING_GATE_APPROVAL`, gate reject means no M6, and gate downgrade or approved tier resolution affects M6 tier. `[implementation_aligned_interpretation]`
- Runtime manifestation: no approvals => `waiting_gate_approval`; gate approve only => `waiting_ticket_approval` with M6 ticket present; gate reject => `rejected` with no M6 ticket. `[observed_in_runtime_output]`

### 9. Audit / Logs Required

- Frozen docs: the playbook expects `gate_decision_log`. `[documented]`
- Codex current baseline: current behavior records the full M5 artifact in stage snapshots and separately records `Gate Approval` as its own audit stage, but does not emit a separately named `gate_decision_log`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay outputs include the `M5 Final Gatekeeping Engine` stage snapshot and, when used, a separate `Gate Approval` audit stage. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: the current blocker matrix is broader than the frozen docs publish explicitly. `[implementation_aligned_interpretation]`
- `missing freeze`: Gate Approval is currently strongly coupled to M6 entry and tier resolution, but that coupling is only partially frozen in docs. `[implementation_aligned_interpretation]`
- `spec drift`: the named-log expectation is not matched one-for-one by current log naming. `[implementation_aligned_interpretation]`

### 11. Risks

- The blocker / degraded boundary is not fully frozen, so live behavior can change materially during upgrade if not locked first. `[unresolved_gap]`
- Operators may assume Gate Approval is only advisory, while current behavior makes it a hard control point for whether M6 can exist. `[implementation_aligned_interpretation]`

### 12. Must Freeze Before Upgrade

- Freeze the full M5 blocker / downgrade matrix. `[implementation_aligned_interpretation]`
- Freeze the exact semantics of Gate Approval, especially how `downgrade` and optional approved tier interact with `suggested_tier`. `[implementation_aligned_interpretation]`
- Freeze the blocker vs degraded boundary. `[unresolved_gap]`

### 13. Acceptance Evidence Needed

- A live stale-execution blocker case. `[unresolved_gap]`
- A wide-spread blocker case. `[unresolved_gap]`
- A basis-deviation degraded case that caps green without blocking. `[implementation_aligned_interpretation]`

---

## M6 Execution Risk Ticket

### 1. Module Goal

- Frozen docs: M6 generates the final futures execution risk ticket but must not auto-execute, auto-renew, or auto-roll. `[documented]`
- Codex current baseline: M6 is the final automated ticket-construction stage, but its output is still `manual_only` and remains downstream of Gate Approval and upstream of Ticket Approval. `[implementation_aligned_interpretation]`
- Runtime manifestation: with gate approval but without ticket approval, the workflow reaches `waiting_ticket_approval` and includes a full `execution_risk_ticket` object. `[observed_in_runtime_output]`

### 2. In Scope / Out of Scope

- In scope: final execution symbol, final entry/stop/target, invalidations, time stop, event rules, continuity note, and re-entry governance. `[documented]`
- Out of scope: order placement, auto-roll, auto-renew, and extending exhausted episodes without a new episode cycle. `[documented]`
- Codex current baseline: M6 also enforces downstream admission rules that determine whether ticket generation is allowed at all. `[implementation_aligned_interpretation]`

### 3. Current Input Contract

- Frozen docs: M6 depends on a non-red gate, current regime / episode linkage, and upstream research ticket data. `[inferred_from_docs]`
- Codex current baseline: current M6 consumes `CanonicalMarketContext`, `RegimeDecision`, `EpisodeSnapshot`, `GatekeepingDecision`, approved tier, and `ResearchRiskTemplate`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output with gate approval shows `execution_risk_ticket` clearly derived from gate color, approved tier, research template, and execution snapshot. `[observed_in_runtime_output]`

### 4. Current Output Contract

- Frozen docs: required outputs include `parent_regime_id`, `episode_version_id`, `entry_zone_final`, `hard_stop_final`, `soft_target_final`, event rules, continuity note, roll flag, and `reentry_allowed_after_exhaustion`. `[documented]`
- Codex current baseline: current output also includes `starter_size_hint`, `trade_ticket_final`, `gate_color`, `status`, `execution_signal`, helper states, and notes. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay output shows all of these fields, including a structured `trade_ticket_final` string with sections. `[observed_in_runtime_output]`

### 5. Decision Logic / State Logic

- Frozen docs: no ticket on red gate; no auto-roll; re-entry after exhaustion must be explicit. `[documented]`
- Codex current baseline: current M6 validates preconditions first, may downgrade half-tier to starter under near-event or medium-deviation conditions, maps research zones into execution overlap zones, basis-adjusts targets, and builds continuity / event-handling sections into the final ticket. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample produces `position_tier="starter"`, a final entry overlap zone around live execution prices, and `execution_signal="manual_only"`. `[observed_in_runtime_output]`

### 6. Blocking Conditions

- Frozen docs: `overall_gate=red` and too-close expiry must block; no auto-roll is allowed. `[documented]`
- Codex current baseline: current M6 also blocks on `approved_tier=none`, missing front contract, invalid research draft, invalid regime, missing invalidation text, non-ticketable episode state, and large live-vs-research deviation. `[implementation_aligned_interpretation]`
- Runtime manifestation: when gate approval is rejected, M6 is not generated at all; current acceptance fixtures also show red gate fully blocking M6. `[observed_in_runtime_output]`

### 7. Degraded Conditions

- Frozen docs: ticketing remains manual even when a ticket exists. `[documented]`
- Codex current baseline: current M6 degrades tier from half to starter when event proximity is `near` or deviation is `medium`, and uses continuity notes instead of auto-roll when expiry enters roll-attention zone. `[implementation_aligned_interpretation]`
- Runtime manifestation: the positive replay sample shows a `starter` ticket with `event_proximity_state="near"` and `status="pending_approval"` before Ticket Approval. `[observed_in_runtime_output]`

### 8. Manual Inputs / Approval Points

- Frozen docs: `Ticket Approval` is a formal manual decision point with `approve / reject`. `[documented]`
- Codex current baseline: Gate Approval is a hard prerequisite for M6 existence, while Ticket Approval is a hard prerequisite for final `approved` ticket status. `[implementation_aligned_interpretation]`
- Runtime manifestation: gate approve only => `waiting_ticket_approval` and `status="pending_approval"`; gate+ticket approve => `ready_for_execution` and `status="approved"`; ticket rejection path is implemented even though not directly sampled in runtime here. `[observed_in_runtime_output]`

### 9. Audit / Logs Required

- Frozen docs: the playbook expects `ticket_generation_log` and `contract_roll_attention_log`; acceptance docs require final `trade_ticket_final`. `[documented]`
- Codex current baseline: current behavior records an `M6 Execution Risk Ticket` stage snapshot, a `Ticket Approval` stage, and a `Ticket Status` stage, but does not emit separately named `ticket_generation_log` or `contract_roll_attention_log`. `[implementation_aligned_interpretation]`
- Runtime manifestation: replay outputs show `M6 Execution Risk Ticket`, `Ticket Approval`, and `Ticket Status` stages. `[observed_in_runtime_output]`

### 10. Drift vs Frozen Spec

- `implementation extension`: current M6 admission rules are narrower than the frozen docs describe. `[implementation_aligned_interpretation]`
- `missing freeze`: the current dependency between M2 episode state, M5 approved tier, and M6 admission is behaviorally strong but only partially frozen. `[implementation_aligned_interpretation]`
- `spec drift`: the named-log expectation does not match one-for-one with current runtime log names. `[implementation_aligned_interpretation]`

### 11. Risks

- Upgrade work could unintentionally widen or narrow ticket eligibility because the present admission matrix is not frozen clearly. `[unresolved_gap]`
- Ticket Approval may be misread as merely cosmetic even though it currently controls final executable status. `[implementation_aligned_interpretation]`

### 12. Must Freeze Before Upgrade

- Freeze the M6 admission matrix explicitly. `[implementation_aligned_interpretation]`
- Freeze the exact relationship between M2 ticketable episode states, M5 approved tier, Gate Approval, and Ticket Approval. `[implementation_aligned_interpretation]`
- Freeze the expected continuity / roll-attention audit shape. `[implementation_aligned_interpretation]`

### 13. Acceptance Evidence Needed

- A ticket-reject runtime case showing `status="rejected"` after ticket creation. `[unresolved_gap]`
- A roll-attention case with `roll_attention_flag=true` and non-auto-roll continuity note. `[unresolved_gap]`
- A direct runtime case for `REPRICING_CONFIRMATION` ticket generation. `[unresolved_gap]`

---

## Cross-Module Current Spec Findings

- `M1.5` formally exists in the current frozen version, in the current implementation, and in current runtime output. `[documented]`
- The current canonical mid-layer subject is `EpisodeState`, not `ThesisState`; `ThesisState` remains a compatibility alias in code. `[implementation_aligned_interpretation]`
- `M5/M6` approvals are behaviorally hard-bound to workflow progression:
  - no gate approval => stop before M6
  - gate rejection => reject chain
  - gate approval => M6 may exist
  - no ticket approval => stop at pending ticket
  - ticket approval => final ready state `[observed_in_runtime_output]`
- `fair_value_estimate` governance is frozen only partially:
  - docs freeze it as manual research input
  - current live implementation sources it from config
  - current M3 behavior uses it directly as `fair_value_proxy`
  - the governance of that handoff is not fully frozen `[implementation_aligned_interpretation]`
- Blocker vs degraded boundaries are only fully sharp in some places:
  - live IV missing is clearly blocker
  - red gate clearly blocks ticketing
  - many M5/M6 blocker vs downgrade edges are behaviorally real but not yet fully frozen `[implementation_aligned_interpretation]`
