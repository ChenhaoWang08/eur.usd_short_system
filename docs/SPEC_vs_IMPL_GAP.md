# SPEC_vs_IMPL_GAP

Status: `draft_gap_analysis_v1`

## Scope Note

- This document compares the current implementation against the Phase A baseline:
  - `docs/SPEC_BASELINE_V1.md`
  - `docs/MODULE_RULE_APPENDIX.md`
- Unlike Phase A, this document uses implementation and test evidence.
- The goal is not to re-spec the whole system from code, but to separate:
  - true spec drift
  - spec under-definition
  - implementation detail that is already stable enough to ratify in the next spec revision

## Version Framing

- Current frozen direction is still `regime-aware thesis / event-driven execution`.
- So the answer to “当前版本（事件层策略）有没有启动” remains: yes, the event-driven layer is already part of the current version.
- The main unfinished area is not whether event logic exists, but that live event activation is still only partially bridged:
  - live mode defaults to neutral event metadata
  - `EventOverride` is the only approved live exception object
  - there is not yet a fully automated live event bridge / event activation layer
- That means the current spec baseline is usable as the launch point for the next version, but the next version should freeze a stronger event activation design explicitly.

## Comparison Legend

- `Aligned`: implementation matches the baseline at the rule level.
- `Aligned, Impl Richer`: implementation matches the baseline and adds stable detail not yet frozen in docs.
- `Partial Gap`: implementation behavior is materially narrower or broader than the current baseline and should be ratified.
- `Spec Gap`: current docs intentionally do not freeze enough detail; implementation and tests already do.

## Executive Summary

| Module | Status | Summary |
| --- | --- | --- |
| `M0 Data Adapter` | Aligned, Impl Richer | Core boundary is preserved; runtime-mode, assembly logging, and structured live errors are more explicit than the baseline. |
| `M1 Driver Pack` | Aligned, Impl Richer | Live IV blocking matches the baseline; replay degraded-vol behavior is implemented but not fully frozen in docs. |
| `M1.5 Regime Layer` | Aligned, Impl Richer | Regime ownership and rollback path match; scoring thresholds and fallback details are implementation-defined. |
| `M2 Episode State Machine` | Spec Gap | Implementation contains a concrete transition matrix and invalidation logic that the baseline does not fully freeze yet. |
| `M3 Mispricing / Watchlist` | Spec Gap | Implementation and tests already freeze a much more specific watchlist matrix than the current appendix. |
| `M4 Research Risk Template` | Aligned, Impl Richer | Live IV blocking and draft generation align; confidence grading and extra draft fields exceed the current baseline. |
| `M5 Final Gatekeeping` | Partial Gap | Core timing-only boundary aligns, but implementation has more hard blockers and downgrade rules than the baseline currently publishes. |
| `M6 Execution Risk Ticket` | Partial Gap | Ticket structure aligns, but implementation has tighter admission rules and richer continuity logic than the baseline freezes. |

## High-Level Conclusion

- No major architectural contradiction was found between the current implementation and the Phase A baseline.
- The main pattern is `documentation lag`, not `implementation rebellion`.
- The biggest under-specified modules are `M2`, `M3`, `M5`, and `M6`.
- The biggest next-version design area is still the live event layer:
  - today it is `event-driven execution with neutral live defaults + optional manual bridge`
  - the next version can evolve this into `event driven + 启动` by replacing those neutral defaults with formal event activation rules

---

## Module-by-Module Findings

## M0 Data Adapter Layer

Status: `Aligned, Impl Richer`

### What Matches The Baseline

- `signal_object != execution_object` is preserved.
- `signal_exec_basis` and `basis_deviation_flag` are produced.
- Live mode blocks when `EUR/USD implied vol` is missing or unusable.
- `EventOverride` remains the only approved live exception object and is restricted to `event_*` fields.
- `fair_value_estimate` remains a research-layer manual input rather than fake market data.

### What The Implementation Adds

- Explicit `runtime_mode` is attached to the canonical market context.
- `snapshot_assembly_log` is emitted and carried forward.
- Live blocking is raised through structured `WorkflowRuntimeError` objects rather than only implicit failure.
- `override_log` is carried into the engine audit trail as its own auditable record.

### Gap / Drift Assessment

- No rule conflict found.
- The main doc gap is that the baseline does not yet formally freeze:
  - the structured runtime-error model
  - `snapshot_assembly_log`
  - the exact provenance fields now present in live snapshots

### Next Spec Action

- Ratify the runtime error contract and the minimum M0 provenance / assembly log shape.
- Freeze live-mode blocking codes as part of the operational spec, not only as implementation detail.

---

## M1 Driver Pack

Status: `Aligned, Impl Richer`

### What Matches The Baseline

- M1 remains a research-driver layer, not a trade-decision layer.
- OIS, spread, curve, and vol are handled together.
- `driver_snapshot_summary` is produced.
- Live missing IV is not treated as a normal degraded path.

### What The Implementation Adds

- Replay mode allows missing IV and degrades the vol driver to a neutral path.
- The driver pack emits more explicit component values and summary detail than the baseline currently requires.

### Gap / Drift Assessment

- No contradiction found for live mode.
- Replay-mode degraded behavior is real, tested behavior, but the current baseline only partially freezes it.

### Next Spec Action

- Explicitly publish the replay-vs-live volatility rule split:
  - `live`: blocking
  - `replay`: neutral / degraded allowed for regression continuity

---

## M1.5 Regime Layer

Status: `Aligned, Impl Richer`

### What Matches The Baseline

- Regime ownership stays upstream of timing and ticketing.
- Regime outputs remain `short_eur_favorable / neutral / short_eur_invalid`.
- The rollback concept still exists through a configuration path that can disable the regime layer.

### What The Implementation Adds

- Concrete scoring thresholds and reason assembly.
- A fallback path that forces the workflow back to the older event-driven shape when the regime layer is disabled.

### Gap / Drift Assessment

- No hard drift found.
- The docs do not yet freeze the exact scoring table or fallback language.

### Next Spec Action

- Decide whether the regime scoring thresholds should remain implementation-owned or become part of the next frozen spec.

---

## M2 Episode State Machine

Status: `Spec Gap`

### What Matches The Baseline

- Neutral regime does not keep a tradable episode open.
- Exhausted episodes do not stay alive automatically.
- Reseed under the same parent regime is supported.
- `EPISODE_INVALIDATED` is a legal state.

### What The Implementation Freezes Beyond The Baseline

- A concrete `_ALLOWED_TRANSITIONS` matrix exists.
- `EPISODE_INVALIDATED` has explicit transition handling.
- Reseed, exhaustion, invalidation, and confirmation rules are operationalized in code.
- Transition validity is enforced rather than treated as descriptive guidance.

### Gap / Drift Assessment

- This is the clearest case of `spec under-definition`.
- The current appendix names the state family correctly, but does not fully publish:
  - the full transition matrix
  - invalidation trigger criteria
  - transition precedence when multiple signals conflict
  - exact reseed gating conditions

### Next Spec Action

- Lift the implemented M2 transition matrix into the formal appendix.
- Freeze invalidation, exhaustion, and reseed rules explicitly.
- Decide whether transition precedence should be normative or still implementation-owned.

---

## M3 Mispricing / Watchlist

Status: `Spec Gap`

### What Matches The Baseline

- M3 produces the expected watchlist and mispricing outputs.
- Low vol does not create a window by itself.
- Reseed can reopen the watchlist under the same regime.
- Exhausted / invalidated paths do not keep the old window active.

### What The Implementation Freezes Beyond The Baseline

- Concrete watchlist decision rules exist for:
  - `high_priority`
  - `on`
  - `off`
- Concrete helper states are emitted:
  - `regime_alignment_state`
  - `episode_alignment_state`
  - `divergence_state`
  - `iv_state`
  - `watchlist_note_auto`
- Research entry reference zoning is already derived here.
- Decay and exit rules are more explicit than the current appendix.

### Gap / Drift Assessment

- This module is mostly a ratification problem, not an implementation conflict.
- The current baseline intentionally stops short of a full scoring matrix, while implementation and unit tests already behave as if such a matrix is frozen.

### Next Spec Action

- Ratify the full M3 watchlist matrix from implementation + tests.
- Publish the helper-state taxonomy as part of the official contract if it is now considered stable.

---

## M4 Research Risk Template

Status: `Aligned, Impl Richer`

### What Matches The Baseline

- M4 stays on the research side and produces a draft risk template, not the final execution ticket.
- Live missing IV is not allowed to flow through as a normal path.
- M4 depends on upstream regime / episode / watchlist context.

### What The Implementation Adds

- `draft_confidence` is concretely tiered.
- Additional fields and notes are emitted, including research-side invalidation framing and operational notes.
- Replay mode with missing IV can still produce a low-confidence draft.

### Gap / Drift Assessment

- No hard conflict found.
- The docs do not currently freeze:
  - the confidence-grading rules
  - the exact extra draft fields
  - the replay degraded-confidence path

### Next Spec Action

- Decide which M4 fields are now mandatory contract fields versus implementation-added helper fields.
- Ratify whether replay low-confidence drafting should remain a formal regression-only allowance.

---

## M5 Final Gatekeeping

Status: `Partial Gap`

### What Matches The Baseline

- M5 uses execution-layer timing inputs.
- M5 does not create or rewrite the regime thesis.
- Near-expiry blocking exists.
- Red gate blocks downstream ticketing.
- Output contract still centers on `ta_signal`, `price_action_signal`, `overall_gate`, `suggested_tier`, and `final_gate_note_auto`.

### Where Implementation Is Broader Than The Baseline

- Implementation hard-blocks additional cases that the baseline does not yet fully publish:
  - `watchlist_off`
  - invalid research draft
  - missing `days_to_expiry`
  - missing execution last price
  - `execution_stale`
  - `spread_too_wide`
  - `event_too_close`
- Implementation also contains concrete downgrade rules for:
  - medium / large live-vs-research deviation
  - event proximity
  - expiry proximity
  - basis deviation
  - neutral regime gate cap

### Gap / Drift Assessment

- The implementation still respects M5's scope boundary.
- The real gap is that the current appendix publishes only boundary examples, while code and tests already implement a decision matrix.
- This is slightly more than a pure spec gap because some of those extra blockers can materially change live outcomes and should be explicitly ratified.

### Next Spec Action

- Freeze the full M5 blocker / downgrade matrix.
- Separate:
  - thesis-invalid blockers
  - execution-quality blockers
  - timing downgrades
- Confirm which blocker set is intended for the next live version.

---

## M6 Execution Risk Ticket

Status: `Partial Gap`

### What Matches The Baseline

- No ticket is issued on red gate.
- Ticket remains human-execution only.
- Contract continuity fields remain explicit.
- Parent regime and episode linkage are preserved.
- No auto-roll / auto-renew path exists.

### Where Implementation Is Narrower Or Richer Than The Baseline

- Implementation only tickets specific episode states rather than any non-red upstream state.
- Implementation blocks ticket generation on additional conditions such as:
  - invalid regime
  - invalid research draft
  - missing invalidation content
  - contract too close
  - large live-vs-research deviation
- Ticket text is richer than the baseline and already includes structured sections such as continuity guidance.
- `reentry_allowed_after_exhaustion` is driven directly from episode reseed eligibility.

### Gap / Drift Assessment

- Ticket structure aligns well with the current baseline.
- The main issue is that ticket admission rules are now tighter in implementation than in the baseline wording.
- This should be ratified before the next version to avoid ambiguity around when M6 is even allowed to speak.

### Next Spec Action

- Freeze an explicit M6 admission matrix.
- Decide whether ticket eligibility should remain limited to specific episode states.
- Ratify the richer ticket template sections if they are now operationally required.

---

## Cross-Cutting Findings

## 1. Runtime Error Model Is Now Real, But Not Fully Specified

- Live adapters and upstream modules now emit structured blocking errors with explicit codes.
- The Phase A baseline only partially captured this.
- This should become part of the formal operational spec because it changes how live failure is observed, logged, and triaged.

## 2. Provenance And Auditability Have Moved Beyond The Original Baseline

- The implementation now carries richer audit objects such as:
  - `fetch_log`
  - `override_log`
  - `snapshot_assembly_log`
  - `runtime_mode`
- This is good and consistent with the project direction, but the next spec revision should publish the minimum required log set formally.

## 3. Replay And Live Are Now Intentionally Asymmetric

- `live` treats missing IV as blocking.
- `replay` still permits missing IV for regression continuity and degrades to a neutral / low-confidence path.
- That asymmetry is already backed by tests and should now be explicitly written into the spec.

## 4. Live Event Logic Is Still Only Partially Activated

- Current live behavior still defaults event metadata to a neutral placeholder when no `EventOverride` is provided.
- This is consistent with the current baseline and audit notes.
- It is also the clearest open area for the next version.

## 5. Live Fair Value Sourcing Is Still Under-Specified

- The baseline correctly keeps `fair_value_estimate` as a manual research-layer input.
- The implementation currently supplies it through a configured manual value in live mode.
- The spec does not yet freeze whether live fair value should be:
  - operator-entered per run
  - config-defaulted
  - model-produced by a future research service
- This should be clarified before the next version expands live automation.

## 6. Tests Are Already Acting As Rule-Ratifiers

- `tests/unit/test_module_rule_tables.py`
- `tests/integration/test_workflow.py`
- `tests/replay/test_acceptance_replays.py`
- `tests/unit/test_lseg_adapter.py`

- These tests already freeze behavior for:
  - M2 reseed
  - M3 high-priority and reseed behavior
  - M5 near-event downgrade behavior
  - M6 regime / episode linkage
  - live IV and live OIS blocking
  - replay degraded missing-IV behavior

- That means the next spec revision should treat these rules as already semi-frozen in practice.

---

## Priority Actions For The Next Spec Revision

1. Freeze the `M2` transition matrix and invalidation / reseed rules.
2. Freeze the `M3` watchlist matrix and helper-state taxonomy.
3. Freeze the full `M5` blocker / downgrade table.
4. Freeze the `M6` ticket admission matrix and richer ticket template.
5. Publish the runtime error and audit-log contract as first-class operational spec.
6. Explicitly formalize the `live` vs `replay` missing-IV split.
7. Decide the target design for live event activation in the next `event driven + 启动` version.
8. Clarify the long-term sourcing rule for live `fair_value_estimate`.

## Suggested Reading Order For The Next Phase

1. `docs/SPEC_BASELINE_V1.md`
2. `docs/MODULE_RULE_APPENDIX.md`
3. `docs/SPEC_vs_IMPL_GAP.md`
4. Implementation ratification by module, starting with `M2`, then `M3`, then `M5`, then `M6`

## Bottom Line

- The current implementation is broadly consistent with the current spec baseline.
- The real issue is that the implementation and tests already define more than the docs do.
- For the next version, the most valuable work is not re-arguing the architecture; it is ratifying the already-implemented rule tables and then upgrading the live event layer from `neutral defaults + manual bridge` to a true event activation design.
