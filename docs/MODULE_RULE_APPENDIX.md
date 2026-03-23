# MODULE_RULE_APPENDIX

Status: `draft_rule_appendix_from_docs_only`

## Scope Note

- This appendix merges documented rule tables and rule statements into a baseline appendix.
- It is intentionally derived from documentation only.
- Where the docs do not fully freeze a rule, the appendix marks that gap explicitly instead of inferring from implementation.

## Sources Used

- `docs/PROJECT_BRIEF.md`
- `docs/INTERFACE_CONTRACTS.md`
- `docs/ACCEPTANCE_TESTS.md`
- `docs/ENGINEERING_PLAYBOOK.md`
- `docs/architecture.md`
- `docs/SSOT_v1.md`
- `docs/audits/live_iv_mandatory_patch.md`
- `docs/audits/lseg_ois_live_patch.md`

## Table Conventions

- `Hard Rule`: explicitly blocking / must / must not.
- `Operational Rule`: expected normal behavior or required output.
- `Open Gap`: current docs do not fully freeze the exact decision rule.

---

## M0 Rule Table — Signal Admission, Live Exceptions, and Blocking

| Rule Area | Baseline Rule | Type | Source |
| --- | --- | --- | --- |
| Object mapping | `signal_object` and `execution_object` must remain explicitly distinct. | Hard Rule | PB, IC, AT |
| Live exception boundary | Live mode only allows `EventOverride` as the exception object. | Hard Rule | IC, AT |
| Override scope | `EventOverride` may only override `event_*` fields and must never override spot, OIS, yields, vol, bid, ask, or last. | Hard Rule | IC, AT |
| Override lifecycle | `EventOverride` must be structured, auditable, and TTL-bound; expired overrides must stop applying. | Hard Rule | IC, AT |
| Manual research input | `fair_value_estimate` remains a research-layer manual input and must not be disguised as live market data. | Operational Rule | IC, AT, PB |
| Live IV requirement | In live mode, `eurusd_iv` is a required research-layer field. | Hard Rule | PB, IC, AT, AU-IV |
| Live IV failure semantics | Live + missing IV config, failed IV fetch, or unusable IV value must block before normal research flow. | Hard Rule | AT, AU-IV |
| OIS requirement | The four OIS change fields are currently treated as truly blocking for the live path. | Hard Rule | AU-OIS |
| Basis output | M0 must emit `signal_exec_basis` and `basis_deviation_flag`. | Operational Rule | PB, AT, AR |
| Freshness output | M0 must emit freshness / provenance / error-state semantics. | Operational Rule | IC, AT |

---

## M1 Rule Table — Driver Validity and Volatility Handling

| Rule Area | Baseline Rule | Type | Source |
| --- | --- | --- | --- |
| Driver coverage | M1 must cover OIS, spread, curve, and vol together. | Operational Rule | AT, AR, SSOT |
| Trading conclusion boundary | M1 must not directly output a trade conclusion. | Hard Rule | AR, SSOT |
| Driver summary | `driver_snapshot_summary` is required. | Operational Rule | AT, IC |
| Live missing IV | Live missing IV must not be treated as a normal degraded vol path. | Hard Rule | AT, AU-IV |
| Volatility role | Low volatility is a support / enhancement signal, not a standalone thesis origin. | Operational Rule | AT, SSOT |
| OIS dependence | OIS fields are treated as essential enough that current live docs do not support a normal degraded-continue path when they are missing. | Hard Rule | AU-OIS |
| Partial market-field absence | Snapshot contracts allow some partial OIS / curve absence, but the docs do not freeze a detailed M1 degraded scoring table. | Open Gap | IC |

---

## M2 Transition Table — Episode State Machine

| Prior Context | Documented Trigger / Condition | Expected Outcome | Type | Source |
| --- | --- | --- | --- | --- |
| Higher-level regime is `neutral` | No active tradable episode should be open under a neutral regime. | `EPISODE_IDLE` or no active episode path. | Operational Rule | AR, AT |
| Higher-level regime remains favorable and a new tradable window exists | Episode should represent a new tradeable phase under the current regime. | Active episode output with valid `episode_version_id`, `episode_expiry_hint`, and parent regime link. | Operational Rule | PB, IC, AT |
| Positive path with favorable regime, supportive drivers, and unresolved price-vs-signal gap | Positive acceptance sample. | `MISPRICING_WINDOW` or `REPRICING_CONFIRMATION`. | Operational Rule | AT |
| Current episode exhausted and no new reseed condition exists | Old window must not be kept alive. | `EPISODE_EXHAUSTED`; watchlist should not continue on the old window. | Hard Rule | PB, IC, AT |
| Previous state was `EPISODE_EXHAUSTED` and a new gap re-expands with fresh supporting drivers | Same regime may legally reopen a new episode. | New `episode_version_id`; reseed allowed. | Operational Rule | PB, IC, AT, SSOT |
| Regime invalidation | Current docs name `EPISODE_INVALIDATED` as a legal output state, but do not fully freeze the exact transition triggers. | Exact transition criteria remain unspecified in docs. | Open Gap | IC |
| Manual intervention | Manual continuation of an old episode is not allowed. | No manual “续命” path. | Hard Rule | PB |

---

## M3 Rule Table — Mispricing and Watchlist

| Rule Area | Baseline Rule | Type | Source |
| --- | --- | --- | --- |
| Core outputs | M3 must emit `fair_value_proxy`, `price_vs_signal_gap`, `mispricing_score`, `watchlist_status`, `window_generation_reason`, `window_decay_reason`, and `window_reseed_flag`. | Operational Rule | AT |
| High-priority constraint | If `watchlist_status = high_priority`, `window_generation_reason` must be present. | Hard Rule | IC |
| Low-vol boundary | Low volatility may only enhance an existing window; it cannot by itself create `high_priority`. | Hard Rule | IC, AT, SSOT, AR |
| Regime independence | Watchlist `off` does not mean the regime is invalid. | Operational Rule | IC |
| Multiple windows under one regime | The same regime may reopen watchlist windows multiple times, but each reopening must have a new generation reason. | Operational Rule | EP, AR, SSOT |
| Exhausted path without reseed | If an episode is exhausted and no new reseed condition appears, the old watchlist should not remain active. | Operational Rule | AT |
| Reseed positive path | If a favorable regime produces a new expanded gap after exhaustion, `window_reseed_flag = true` and watchlist may reopen. | Operational Rule | AT |
| Full scoring matrix | The docs freeze key boundary rules, but they do not provide a complete numerical watchlist scoring matrix. | Open Gap | PB, IC, AT |

---

## M5 Gatekeeping Table — Timing, Blocking, and Tier Boundary

| Condition / Situation | Expected Gate Result | Tier / Follow-on Effect | Type | Source |
| --- | --- | --- | --- | --- |
| Uses execution-layer timing | M5 must use IBKR realtime data. | Gate result is valid timing output. | Hard Rule | PB, AT, AR |
| `regime_state = short_eur_invalid` | Must block. | `red` path implied; no normal continuation. | Hard Rule | AT |
| Front contract too close to expiry | Must block. | `red`; M6 must not ticket. | Hard Rule | AT |
| Positive path with supportive realtime price and no blockers | `amber` or `green` allowed. | Valid downstream ticket path may exist. | Operational Rule | AT |
| Low volatility alone | Must not create `green`. | No green-by-low-vol shortcut. | Hard Rule | AT |
| Timing-only boundary | M5 may gate timing, but may not create or rewrite regime thesis. | Regime remains upstream-owned. | Hard Rule | IC, EP, AR, SSOT |
| Output contract | Must emit `ta_signal`, `price_action_signal`, `overall_gate`, `suggested_tier`, `final_gate_note_auto`. | Downstream M6 depends on this contract. | Operational Rule | IC, AT |
| Manual gate decision | `Gate Approval` may be `approve`, `downgrade`, or `reject`. | Human decision follows M5 output. | Operational Rule | PB |
| Detailed gate matrix | The docs freeze boundary cases and outcomes, but do not publish the full decision matrix in one place. | Open Gap | PB, IC, AT |

---

## M6 Ticket Template Table — Final Ticket Requirements

| Ticket Section / Rule | Baseline Requirement | Blocking / Boundary Meaning | Type | Source |
| --- | --- | --- | --- | --- |
| Ticket admission | `overall_gate = red` forbids ticket issuance. | No ticket on red gate. | Hard Rule | IC, AT, EP |
| Contract continuity | `contract_continuity_note` and `roll_attention_flag` must exist in the final ticket. | Continuity must be explicit, but no auto-roll is allowed. | Hard Rule | AT, IC |
| Regime linkage | `parent_regime_id` must be included. | Ticket must stay attached to upstream regime. | Operational Rule | AT |
| Episode linkage | `episode_version_id` must be included. | Ticket must stay attached to the current episode. | Operational Rule | AT |
| Re-entry governance | `reentry_allowed_after_exhaustion` must be explicit. | Re-entry requires a new episode, not a revived old ticket. | Hard Rule | AT, SSOT |
| Core risk fields | Final ticket must include entry, stop, target, and invalidation set. | Ticket must remain executable and auditable. | Operational Rule | IC |
| Event handling fields | `event_invalidation`, `event_hold_rule`, `pre_event_reduce_rule`, `post_event_add_rule` must be part of the final ticket structure. | Event handling belongs inside the ticket template. | Operational Rule | IC |
| Time-stop field | `time_stop` must be part of the final ticket. | Ticket must define when the setup expires operationally. | Operational Rule | IC |
| Auto-execution boundary | Ticketing does not mean auto order placement. | Human execution only. | Hard Rule | PB, AR |
| Auto-renew / auto-roll boundary | M6 must not auto-renew or auto-roll a ticket. | Any such behavior is out of scope. | Hard Rule | IC, AT, EP, AR, SSOT |

---

## Appendix Notes For The Next Version

- The baseline already locks in `regime-aware thesis / event-driven execution`.
- The next version can therefore focus on stronger event activation and event auto-bridging rather than re-litigating the full system shape.
- The current documented blockers most relevant to the next step are:
  - live IV is mandatory
  - live OIS mappings are mandatory
  - `EventOverride` is still the only allowed live exception object
  - event metadata is not yet fully automated in live mode
