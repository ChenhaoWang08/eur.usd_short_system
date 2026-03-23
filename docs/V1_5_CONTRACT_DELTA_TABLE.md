# V1.5 Contract Delta Table

Status: `runtime-backfill-from-observed-output`

## Evidence Base

- Requested runtime artifact:
  - `Final1.5.pdf`
  - Status: `not found in repo at audit time`
- Documentation proxy used for reconciliation only:
  - observed replay/stage snapshot output from `examples/sample_payload.json`
- Frozen baseline:
  - [SPEC_BASELINE_V1.md](/Users/chenhaowang/Desktop/futsthuil/docs/SPEC_BASELINE_V1.md)

## Delta Tags

- `unchanged`
- `renamed`
- `split`
- `added`
- `removed`
- `contract mismatch`

## Module-Level Delta

| Module | Frozen v1 contract surface | Observed v1.5 runtime surface | Delta | Notes |
|---|---|---|---|---|
| M0 | standardized market context with basis/freshness/provenance semantics | `CanonicalMarketContext` + `m0_contract` | `added` | v1.5 spec now fixes M0 as a live-only hard-stop admission boundary |
| M1 | `DriverPack` | `EventDriverPack` + `evidence_contract` | `renamed` + `added` | driver fields remain, but evidence ownership is now explicit |
| M1.5 | `RegimeDecision` fields | `RegimeDecision` + `decision_contract` | `unchanged` + `added` | regime owner is the same conceptually, but runtime adds explicit decision trace |
| M2 | `EpisodeState` output family | `EpisodeSnapshot` containing `episode_state` | `split` | state name survives, but runtime contract owner is now snapshot object |
| M3 | `WatchlistDecision` with `fair_value_proxy` | `WatchlistItem` + `tactical_fair_value_proxy` + retained `fair_value_proxy` | `renamed` + `split` | valuation ownership moved from scalar proxy field to canonical structured proxy |
| M4 | `ResearchTicketDraft` with `research_entry_zone` | `ResearchRiskTemplate` + `execution_reference_zone` + retained `research_entry_zone` | `renamed` + `split` | canonical zone is new owner; old zone survives as compatibility mapping |
| M5 | `GateDecision` with gate/tier/deviation fields | `GatekeepingDecision` + `decision_contract` | `renamed` + `added` | blocker/downgrade separation is explicit at runtime |
| M6 | `ExecutionRiskTicket` final ticket surface | `execution_risk_ticket = null` in observed run | `contract mismatch` | frozen baseline expects final ticket surface; this observed sample never reaches M6 |
| Workflow | approval points documented, but no equally explicit surfaced workflow object in frozen baseline | `workflow_contract` | `added` | workflow legality is now its own runtime contract |

## Field-Level Delta by Module

### M0

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `signal_exec_basis` | `signal_exec_basis` | `unchanged` | still present |
| `basis_deviation_flag` | `basis_deviation_flag` | `unchanged` | still present |
| freshness semantics | `research_stale / execution_stale` + `m0_contract.freshness_status` | `split` | summary moved into canonical contract, old booleans retained |
| blocker semantics | implicit blocking semantics | `m0_contract.blocker_*` | `added` | blocker boundary now explicit |
| no explicit required live-source list | `m0_contract.required_live_sources = [IBKR, LSEG]` | `added` | missing either required live source is a hard stop before `M1` |
| no explicit live hard-fail switch | `m0_contract.hard_fail_on_live_unavailable = true` | `added` | missing required live data must block with `error_message = "没有live数据"` |
| no explicit historical fallback prohibition | `m0_contract.historical_fallback_allowed = false` | `added` | historical data is not a valid execution-path substitute |
| no explicit replay prohibition | `m0_contract.replay_allowed = false` | `added` | replay/sample payload may remain docs/test artifacts only, not execution-path input |
| no fixed operator-facing admission error | `m0_contract.error_message = "没有live数据"` | `added` | missing required live data is a hard stop with fixed error text |

Interpretation:

- v1.5 spec now fixes `M0` as a live-only admission gate.
- Missing required live data is a hard stop.
- No historical/replay fallback is permitted on the execution path.
- If an emitted runtime artifact lacks these explicit M0 admission fields, that artifact should be treated as a `contract mismatch` against this spec.

### M1

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `DriverPack` | `EventDriverPack` | `renamed` | runtime naming changed |
| driver component fields | same fields | `unchanged` | OIS / curve / vol evidence still present |
| `driver_strength_score` | `driver_strength_score` | `unchanged` | retained helper |
| no explicit evidence owner | `evidence_contract` | `added` | canonical evidence layer now explicit |

### M1.5

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `regime_state` | `regime_state` | `unchanged` | still canonical regime label |
| `regime_confidence` | `regime_confidence` | `unchanged` | still present |
| `regime_version_id` | `regime_version_id` | `unchanged` | still present |
| `regime_change_log` | `regime_change_log` | `added` | runtime richer than frozen baseline |
| no explicit contract trace | `decision_contract` | `added` | owner/reason/ambiguity now explicit |

### M2

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `episode_state` | `episode_snapshot.episode_state` | `unchanged` | state label survives |
| `episode_status` | `episode_snapshot.episode_status` | `unchanged` | still present |
| `episode_version_id` | `episode_snapshot.episode_version_id` | `unchanged` | still present |
| `episode_expiry_hint` | `episode_snapshot.episode_expiry_hint` | `unchanged` | still present |
| `state_transition_reason` | `state_transition_reason` | `unchanged` | still present |
| `state_transition_log` | `state_transition_log` | `added` | runtime emits richer embedded log |
| no explicit legality/permission fields | `transition_legal / transition_rule_applied / downstream_permission / ticketable_state` | `added` | M2 contract richer than frozen baseline |

### M3

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `fair_value_proxy` | `fair_value_proxy` | `unchanged` | retained output |
| `price_vs_signal_gap` | `price_vs_signal_gap` | `unchanged` | retained output |
| `mispricing_score` | `mispricing_score` | `unchanged` | retained output |
| `WatchlistDecision` | `WatchlistItem` | `renamed` | runtime naming changed |
| no canonical structured valuation owner | `tactical_fair_value_proxy` | `added` | current runtime owner of valuation input |
| no structured fallback status | `tactical_fair_value_proxy.fallback_triggered / availability_status / valuation_mode` | `added` | fallback visibility is explicit |

### M4

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `research_entry_zone` | `research_entry_zone` | `unchanged` | retained output |
| `research_invalidation` | `research_invalidation` | `unchanged` | retained output |
| `episode_invalidation` | `episode_invalidation` | `unchanged` | retained output |
| `regime_invalidation` | `regime_invalidation` | `unchanged` | retained output |
| `event_invalidation` | `event_invalidation` | `unchanged` | retained output |
| `research_soft_target` | `research_soft_target` | `unchanged` | retained output |
| `ResearchTicketDraft` | `ResearchRiskTemplate` | `renamed` | runtime naming changed |
| no canonical structured zone owner | `execution_reference_zone` | `added` | current runtime owner of reference-zone semantics |
| no explicit validity helper | `is_valid / draft_confidence / execution_reference_zone.availability_status` | `added` | runtime richer than frozen baseline |

### M5

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `overall_gate` | `overall_gate` | `unchanged` | retained output |
| `suggested_tier` | `suggested_tier` | `unchanged` | retained output |
| `live_vs_research_deviation` | `live_vs_research_deviation` | `unchanged` | retained output |
| `GateDecision` | `GatekeepingDecision` | `renamed` | runtime naming changed |
| no explicit blocker/downgrade contract | `decision_contract` | `added` | current runtime separates blocker/downgrade/info |
| no explicit manual flag | `manual_gate_required` | `added` | current runtime exposes gate approval requirement |

### M6

| Frozen v1 field | Observed runtime field | Delta | Note |
|---|---|---|---|
| `ExecutionRiskTicket` | `null` | `contract mismatch` | this observed run stops at gate approval boundary |
| `entry_zone_final` | not observed | `contract mismatch` | no ticket object in this run |
| `trade_ticket_final` | not observed | `contract mismatch` | no ticket object in this run |
| no explicit admission contract in frozen baseline | not observed in this run | `added` in implementation, but `not evidenced` here | current runtime supports `admission_contract`, but not in this sample |

### Workflow

| Frozen v1 surface | Observed runtime field | Delta | Note |
|---|---|---|---|
| approval points documented as process steps | `workflow_contract` | `added` | workflow legality is now a first-class contract |
| no explicit action matrix | `legal_action_matrix` | `added` | current runtime surfaces legal actions per state |
| no explicit illegal-attempt list | `illegal_action_attempts` | `added` | current runtime makes stray approvals auditable |

## Special Reconciliation: `thesis_state` / `regime_state` / `episode_state`

| Term | Frozen v1 meaning | Observed v1.5 runtime meaning | Delta |
|---|---|---|---|
| `regime_state` | high-level thesis / macro environment result | still the high-level regime result under `RegimeDecision` | `unchanged` |
| `episode_state` | tradable-window stage under the regime | still the tradable-window stage, now emitted under `EpisodeSnapshot` | `unchanged` at field level |
| `thesis_state` | not frozen as the preferred canonical runtime subject | compatibility alias returning `episode_state` | `renamed` + `compatibility retained` |

Interpretation:

- The major runtime shift is not `regime_state -> episode_state`.
- The major shift is `thesis_state -> episode_state`, with `EpisodeSnapshot` becoming the explicit canonical runtime owner.

## Special Reconciliation: `thesis_invalidation` / `episode_invalidation` / `regime_invalidation`

| Field | Frozen v1 docs | Observed v1.5 runtime | Delta |
|---|---|---|---|
| `episode_invalidation` | explicit field in `ResearchTicketDraft` and `ExecutionRiskTicket` | explicit field in `ResearchRiskTemplate` and `ExecutionRiskTicket` | `unchanged` |
| `regime_invalidation` | explicit field in frozen v1 | explicit field in runtime | `unchanged` |
| `event_invalidation` | explicit field in frozen v1 | explicit field in runtime | `unchanged` |
| `thesis_invalidation` | not part of the frozen v1 field list | compatibility property that returns `episode_invalidation` | `added` as compatibility alias |

Interpretation:

- The current runtime does not replace `episode_invalidation` with `thesis_invalidation`.
- Instead, it retains `episode_invalidation` as the canonical field and exposes `thesis_invalidation` only as a legacy adapter property.

## Key Reconciliation Conclusions

- The largest deltas are owner-level, not business-meaning-level.
- `M1.5`, `M2`, and `workflow` are more explicit in runtime than in the frozen v1 baseline.
- `M3` and `M4` show the biggest canonical-owner shift:
  - `fair_value_proxy` -> `tactical_fair_value_proxy`
  - `research_entry_zone` -> `execution_reference_zone`
- `M6` cannot be declared evidenced from this observed run, because the workflow never advanced past `waiting_gate_approval`.
