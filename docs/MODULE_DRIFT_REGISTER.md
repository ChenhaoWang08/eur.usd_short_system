# MODULE_DRIFT_REGISTER

Status: `current_version_drift_register`

## Purpose

- This register records where the current version is:
  - consistent with frozen docs
  - richer than frozen docs
  - ambiguous between docs and implementation
  - missing an explicit freeze before upgrade
- It is not a bug-fix plan. It is a drift / ambiguity inventory for upgrade preparation. `[implementation_aligned_interpretation]`

## Drift Type Legend

- `spec drift`: current runtime / implementation no longer matches the documented shape closely enough
- `implementation extension`: current behavior is richer than frozen docs but not obviously contradictory
- `implementation bug`: current behavior appears to violate the intended frozen boundary
- `doc ambiguity`: frozen docs do not make the current intended rule sharp enough
- `missing freeze`: current behavior exists, but upgrade work should not proceed before the rule is explicitly frozen

## Fast Conclusions

- `M1.5` formal existence: `no active drift`; it is present in frozen docs, implementation, and runtime. `[documented]`
- `M2` current subject: canonical current contract is `EpisodeState`; `ThesisState` persists only as compatibility alias in implementation. This is a `doc ambiguity + implementation extension`, not a confirmed bug. `[implementation_aligned_interpretation]`
- `M5/M6` approvals: current runtime binds approvals tightly to workflow state progression, more tightly than the docs describe. This is `missing freeze`, not a bug. `[observed_in_runtime_output]`
- `fair_value_estimate / fair_value_proxy` governance: current behavior is stable enough to describe, but not stable enough to call fully frozen. This is `doc ambiguity + missing freeze`. `[implementation_aligned_interpretation]`
- `blocker vs degraded` boundary: fully frozen only for a subset of paths; elsewhere it is a `missing freeze` problem. `[implementation_aligned_interpretation]`
- No clear `implementation bug` was confirmed from the current document + runtime review. `[implementation_aligned_interpretation]`

## Drift Register

| ID | Module / Area | Drift Type | Current Frozen Docs Say | Current Codex Reconstructed Position | Current Runtime / Implementation Evidence | Upgrade Impact |
| --- | --- | --- | --- | --- | --- | --- |
| DR-01 | M0 runtime error contract | `implementation extension` | Frozen docs require blocking semantics and structured auditability, but do not fully freeze the runtime-error object shape. `[documented]` | Current behavior uses `WorkflowRuntimeError` with `module_name`, `source_tag`, `error_code`, `error_message`, `blocking`, `degraded_mode`, and `payload`. `[implementation_aligned_interpretation]` | Live adapter and M0/M1/M3/M4 boundaries all emit structured blocking errors. `[implementation_aligned_interpretation]` | High: upgrade work can easily break observability or live triage compatibility. |
| DR-02 | M0 provenance / assembly logging | `implementation extension` | Frozen docs require auditability and `override_log`, but do not fully freeze `runtime_mode` or `snapshot_assembly_log`. `[documented]` | Current behavior treats `fetch_log`, `runtime_mode`, and `snapshot_assembly_log` as part of normal output. `[implementation_aligned_interpretation]` | Replay output exposes both snapshot logs and runtime mode directly. `[observed_in_runtime_output]` | High: provenance expectations will matter during system reshaping. |
| DR-03 | M0 live OIS blocker placement | `missing freeze` | Core docs emphasize live IV blocker; OIS blocker wording mainly appears through patch/audit materials. `[documented]` | Current live path treats all four OIS mappings as blocking preconditions before normal research flow. `[implementation_aligned_interpretation]` | Live adapter raises `LSEG_OIS_RIC_MISSING`, `LSEG_OIS_FETCH_FAILED`, and `LSEG_OIS_SOURCE_UNAVAILABLE`. `[implementation_aligned_interpretation]` | High: live data sourcing redesign cannot proceed safely without freezing this. |
| DR-04 | M1 replay-vs-live IV asymmetry | `missing freeze` | Frozen docs sharply define `live` missing IV as blocking. `[documented]` | Current behavior allows `replay` missing IV as neutral degraded regression path while keeping `live` blocking. `[implementation_aligned_interpretation]` | Current tests assert replay missing-IV continuation; positive replay runtime does not hit this path. `[implementation_aligned_interpretation]` | Medium: replay infrastructure and acceptance suites depend on this distinction. |
| DR-05 | M1.5 scoring and fallback details | `implementation extension` | Frozen docs confirm M1.5 exists and must use research data only, but do not freeze its scoring table. `[documented]` | Current behavior uses explicit weights / thresholds and a config-driven fallback when `enable_regime_layer=false`. `[implementation_aligned_interpretation]` | Runtime output shows regime confidence and full regime summary, but not alternative score paths. `[observed_in_runtime_output]` | Medium: regime upgrades may silently alter behavior unless frozen. |
| DR-06 | M2 naming: `EpisodeState` vs `ThesisState` | `doc ambiguity` | Frozen docs consistently use `EpisodeState`. `[documented]` | Current canonical behavior is still `EpisodeState`, but implementation retains `ThesisState`, `ThesisSnapshot`, and `ThesisStateMachine` aliases for compatibility. `[implementation_aligned_interpretation]` | Runtime output uses `episode_snapshot` and `episode_state`, not `thesis_state`. `[observed_in_runtime_output]` | High: naming drift can break contracts, docs, and upgrade narratives. |
| DR-07 | M2 transition matrix | `missing freeze` | Frozen docs require episode transitions, versioning, expiry hint, and reseed support, but do not publish the full transition table. `[documented]` | Current behavior uses an explicit `_ALLOWED_TRANSITIONS` matrix plus inferred-state precedence and reseed rules. `[implementation_aligned_interpretation]` | Runtime output shows positive transition output, but not the full matrix. `[observed_in_runtime_output]` | High: reshaping M2 without freezing this will almost certainly change behavior. |
| DR-08 | M3 watchlist matrix and helper states | `implementation extension` | Frozen docs require core watchlist fields and boundary rules, but not the full helper-state taxonomy. `[documented]` | Current behavior emits alignment states, divergence state, IV state, note fields, and research entry reference zone. `[implementation_aligned_interpretation]` | Replay output shows `regime_alignment_state`, `episode_alignment_state`, `divergence_state`, `iv_state`, and `entry_reference_zone_research`. `[observed_in_runtime_output]` | High: upgrade work will need to know whether these are public contract or internal helper fields. |
| DR-09 | M3 `fair_value_proxy` governance | `doc ambiguity` | Frozen docs require `fair_value_proxy` and separately freeze `fair_value_estimate` as manual research input. `[documented]` | Current behavior effectively defines `fair_value_proxy = fair_value_estimate`; there is no separate proxy model layer. `[implementation_aligned_interpretation]` | Positive replay output shows `fair_value_estimate=1.0685` and `fair_value_proxy=1.0685`. `[observed_in_runtime_output]` | High: this directly affects how next-version event activation and signal-model upgrades should be framed. |
| DR-10 | M4 draft validity / confidence | `implementation extension` | Frozen docs require the research template and block live missing-IV degraded drafting, but do not freeze `draft_confidence` or `is_valid`. `[documented]` | Current behavior makes both fields operationally meaningful and downstream-relevant. `[implementation_aligned_interpretation]` | Replay output shows `draft_confidence="high"` and `is_valid=true`; current code uses these in downstream gating. `[observed_in_runtime_output]` | Medium: M5/M6 behavior already depends on fields not fully frozen. |
| DR-11 | M5 hard-blocker matrix | `missing freeze` | Frozen docs explicitly freeze some blockers such as invalid regime and too-close expiry, but not the full list. `[documented]` | Current behavior additionally blocks `watchlist_off`, invalid research draft, missing expiry / last, `execution_stale`, `event_too_close`, and `spread_too_wide`. `[implementation_aligned_interpretation]` | Current positive replay runtime shows non-blocking amber; blocker breadth is reconstructed from implementation and tests. `[implementation_aligned_interpretation]` | High: live behavior can change materially if this matrix is not frozen before upgrade. |
| DR-12 | M5 manual gate semantics | `missing freeze` | Frozen docs define `Gate Approval`, but do not fully spell out how it binds to M6 entry and tier resolution. `[documented]` | Current workflow makes Gate Approval a hard progression boundary: without it there is no M6, and with reject there is direct workflow rejection. `[implementation_aligned_interpretation]` | `waiting_gate_approval`, `waiting_ticket_approval`, and gate-reject `rejected` were all directly observed on 2026-03-16. `[observed_in_runtime_output]` | High: approval semantics must be frozen before reshaping workflow states. |
| DR-13 | M6 admission matrix | `missing freeze` | Frozen docs say no ticket on red gate and no ticket near expiry, but do not publish the full ticket-admission list. `[documented]` | Current behavior also requires valid research draft, ticketable episode state, non-invalid regime, non-large deviation, non-empty invalidation fields, and approved tier. `[implementation_aligned_interpretation]` | Positive replay output shows ticket generation under allowed conditions; blocked cases are asserted in current tests. `[implementation_aligned_interpretation]` | High: M6 behavior is narrower than the base docs and must be frozen before any upgrade. |
| DR-14 | M6 approval / status lifecycle | `implementation extension` | Frozen docs define `Ticket Approval` but do not fully describe `pending_approval` ticket status as an intermediate object. `[documented]` | Current behavior creates a `pending_approval` ticket, then upgrades it to `approved` or `rejected` after Ticket Approval. `[implementation_aligned_interpretation]` | `waiting_ticket_approval` runtime output shows `status="pending_approval"`; fully approved replay shows `status="approved"`. `[observed_in_runtime_output]` | Medium: approval workflow redesign should not assume M6 only exists after final approval. |
| DR-15 | Named minimum logs vs current runtime audit shape | `spec drift` | Playbook names `watchlist_change_log`, `research_ticket_log`, `gate_decision_log`, `ticket_generation_log`, and `contract_roll_attention_log` explicitly. `[documented]` | Current runtime leans on stage snapshots and audit entries by module / stage name instead of these exact log object names. `[implementation_aligned_interpretation]` | Runtime outputs expose `M3`, `M4`, `M5`, `M6`, `Gate Approval`, and `Ticket Status` stage snapshots rather than the named log family. `[observed_in_runtime_output]` | Medium: audit consumers could be confused if the next version assumes the named logs already exist. |
| DR-16 | Live event activation model | `missing freeze` | Frozen docs already define the system as `regime-aware thesis / event-driven execution`, but do not yet freeze a fully automated live event bridge. `[documented]` | Current live behavior uses neutral event defaults unless a valid `EventOverride` is provided. `[implementation_aligned_interpretation]` | Live adapter code sets `event_name="Live market snapshot"`, `hours_to_event=999.0`, `event_bias=0.0` when no override is provided. `[implementation_aligned_interpretation]` | High: this is the central freeze item before a stronger `event driven + 启动` upgrade. |

## Items That Are Not Currently Registered As Drifts

- `M1.5` formal existence itself is not a drift; it is confirmed aligned across docs, implementation, and runtime. `[documented]`
- `M5` using IBKR realtime data is not a drift; it is aligned across docs and current implementation. `[documented]`
- `M6` not auto-rolling and not auto-executing is not a drift; current behavior remains aligned. `[documented]`
- Live missing-IV blocking is not a drift; it is one of the clearest aligned boundaries. `[documented]`

## Priority Order For Upgrade Preparation

1. `DR-07` M2 transition matrix
2. `DR-11` M5 blocker matrix
3. `DR-13` M6 admission matrix
4. `DR-16` live event activation model
5. `DR-09` fair-value governance
6. `DR-12` manual gate semantics
7. `DR-15` audit / log shape

## Bottom Line

- The dominant pattern is still `implementation richer than frozen docs`, not `implementation visibly wrong`. `[implementation_aligned_interpretation]`
- The most dangerous drift for upgrade work is not a single bug; it is the combination of:
  - under-frozen M2 / M5 / M6 rule tables
  - partially governed fair-value semantics
  - partially automated live event activation `[implementation_aligned_interpretation]`
