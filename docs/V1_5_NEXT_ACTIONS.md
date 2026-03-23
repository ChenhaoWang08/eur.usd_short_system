# V1.5 Next Actions

Status: `minimal-follow-up-only`

## Evidence Base

- Requested runtime source:
  - `Final1.5.pdf`
  - Status: `not found in repo at audit time`
- Documentation proxy used:
  - observed replay/stage snapshot output from `examples/sample_payload.json`
- Frozen baseline:
  - [SPEC_BASELINE_V1.md](/Users/chenhaowang/Desktop/futsthuil/docs/SPEC_BASELINE_V1.md)
  - [ACCEPTANCE_TESTS.md](/Users/chenhaowang/Desktop/futsthuil/docs/ACCEPTANCE_TESTS.md)

## Priority-Ordered Minimal Actions

### 1. Archive the real Final1.5 runtime artifact

- goal:
  - replace the current documentation proxy with the actual `Final1.5.pdf` or its exact generation bundle
  - ensure execution-path evidence is backed by live workspace `IBKR + LSEG`, not replay/sample substitution
- owner:
  - acceptance owner / run owner
- evidence required:
  - authoritative `Final1.5.pdf`
  - generation command
  - input payload path
  - generation timestamp
  - matching stage snapshot or serialized JSON
- rollback concern:
  - if docs are frozen against a proxy instead of the true runtime artifact, later reconciliation may need a second documentation rollback

### 2. Capture one gate-approved sample that reaches M6 admission

- goal:
  - add direct runtime evidence for M6 without changing business logic
- owner:
  - workflow / acceptance owner
- evidence required:
  - one observed run with:
    - valid gate approval
    - `execution_risk_ticket` present
    - `admission_contract` present
    - workflow in `waiting_ticket_approval`
- rollback concern:
  - do not let docs or acceptance language claim final-ticket completion before a real runtime sample exists

### 3. Decide whether M4 legacy zone mapping remains an accepted compatibility state

- goal:
  - resolve whether `legacy_watchlist_zone_mapped` is still accepted as normal v1.5 runtime truth or only a temporary compatibility bridge
- owner:
  - M3/M4 contract owner
- evidence required:
  - one observed run showing canonical zone derivation without legacy mapping, or an explicit decision to retain the mapping
  - confirmation of downstream consumers that still rely on `research_entry_zone`
- rollback concern:
  - removing or downplaying the mapping too early can break current compatibility surfaces and make rollback harder

### 4. Freeze legacy alias posture for `Thesis*` and `thesis_invalidation`

- goal:
  - stop future reviews from treating `ThesisState` or `thesis_invalidation` as co-canonical
- owner:
  - contract owner / docs owner
- evidence required:
  - explicit agreement that:
    - `EpisodeSnapshot` is canonical
    - `ThesisState` is compatibility-only
    - `thesis_invalidation` is compatibility-only alias to `episode_invalidation`
- rollback concern:
  - alias removal or doc demotion must not happen before downstream compatibility callers are fully identified

## Non-Actions

These are intentionally not part of the minimal action set:

- no new module introduction
- no workflow expansion
- no third approval point
- no business-logic rewrite to “make the docs true”
- no assumption that M6 is completed just because M0-M5 are evidenced
- no replay / historical / sample payload use as execution-path substitute for workspace live `IBKR + LSEG`

## Summary

The smallest safe next step is not more code.

It is:

1. get the real `Final1.5.pdf` evidence bundle
2. capture one M6-reaching runtime sample
3. explicitly decide whether the remaining M4 / Thesis compatibility paths are temporary bridges or accepted long-lived compatibility surfaces
