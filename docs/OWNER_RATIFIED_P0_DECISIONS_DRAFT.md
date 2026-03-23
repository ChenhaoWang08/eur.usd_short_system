# OWNER_RATIFIED_P0_DECISIONS_DRAFT

Status: `owner_decision_pack_draft_for_step_2_5`

## Executive Summary

- This document converts the existing Step 2 P0 freeze proposals into an owner-decision-ready ballot pack. `[from_existing_p0_proposal]`
- It does not modify code, does not reopen architecture design, and does not start module implementation. `[from_existing_p0_proposal]`
- The decision problem is no longer “what might the system mean,” but “which level of freezing should owner ratify now for each P0 control point.” `[from_existing_p0_proposal]`
- For every P0 item, the owner decision space is explicitly preserved across four outcomes:
  - `Accepted as v1.5 freeze`
  - `Accepted with narrowed wording`
  - `Deferred with explicit compatibility handling`
  - `Rejected; keep compatibility behavior only` `[owner_decision_option]`
- Recommended decision pattern:
  - `P0-1`: `Option B1`
  - `P0-2`: `Option B1`
  - `P0-3`: `Option B1`
  - `P0-4`: `Option B1`
  - `P0-5`: `Option B1` `[recommendation]`
- Recommendation rationale:
  - the current proposals are directionally strong enough to freeze the core contract now
  - some edge semantics remain under-observed or implementation-adjacent
  - a narrowed freeze captures the stable contract needed for upgrade sequencing without over-ratifying unverified edges `[recommendation]`

## Decision Framework

- `Option A: Accepted as v1.5 freeze`
  - owner ratifies the current proposal substantially as written
  - current proposal wording becomes the frozen v1.5 control-point baseline `[owner_decision_option]`
- `Option B: Accepted with narrowed wording`
  - owner ratifies a smaller, explicitly scoped subset now
  - unresolved edges are deferred, but the accepted subset becomes frozen immediately `[owner_decision_option]`
- `Option C: Deferred with explicit compatibility handling`
  - owner does not freeze the proposal now
  - the system continues under a clearly described compatibility posture until later ratification `[owner_decision_option]`
- `Option D: Rejected; keep compatibility behavior only`
  - owner declines to freeze the proposal
  - only current compatibility behavior remains tolerated, with no new v1.5 freeze authority created for that item `[owner_decision_option]`
- `evidence still missing` means:
  - there is not yet enough direct runtime coverage to justify full owner ratification of every edge rule
  - it does not automatically block a narrowed wording if the stable core can already be named cleanly `[owner_decision_option]`
- `blocks module upgrade if unresolved` means:
  - if the owner picks `Option C` or `Option D`, the next module-freeze or upgrade step would still carry material ambiguity for at least one downstream module family `[owner_decision_option]`

## P0-1 M2 transition matrix

### A. Freeze item

- `P0-1` is the canonical naming, legal state boundary, reseed rule, and downstream permission boundary for the M2 episode-state layer. `[from_existing_p0_proposal]`

### B. Current proposed v1.5 freeze

- Current proposal says:
  - `EpisodeState / EpisodeSnapshot` are canonical
  - `ThesisState` is compatibility-only
  - M2 should freeze a legal transition graph
  - reseed is an admission rule rather than a separate state
  - only `MISPRICING_WINDOW` and `REPRICING_CONFIRMATION` are ticketable downstream `[from_existing_p0_proposal]`

### C. Evidence still missing

- Direct runtime coverage for every exhaustion, invalidation, and reseed branch is still incomplete. `[from_current_runtime_behavior]`
- Current evidence gap does not block a narrowed wording that freezes:
  - canonical naming
  - legal state set
  - ticketable state boundary
  - the principle that exhausted-to-active reopening must be explicitly governed `[from_current_runtime_behavior]`

### D. Decision options for owner

#### 1. Accepted as v1.5 freeze

- resulting wording:
  - ratify the full current proposal, including the legal transition graph, priority ordering, strict reseed rule, and downstream permission matrix. `[owner_decision_option]`
- effect on current behavior:
  - current behavior is expected to converge to the full proposed graph
  - any broader exhausted-to-active reopening would become non-canonical. `[owner_decision_option]`
- effect on compatibility:
  - `ThesisState` may remain as alias only
  - compatibility cannot override the frozen `EpisodeState` contract. `[owner_decision_option]`
- effect on upgrade sequencing:
  - fully unblocks M2-led module freeze sequencing
  - later M3/M4/M6 freeze can rely on the ticketable-state boundary as fixed. `[owner_decision_option]`
- main risk:
  - owner would be freezing parts of the transition graph that are not yet fully observed in runtime and may still contain a reseed-related implementation mismatch. `[owner_decision_option]`

#### 2. Accepted with narrowed wording

- `Option B1`
  - resulting wording:
    - freeze `EpisodeState / EpisodeSnapshot` as canonical
    - freeze the legal state enum
    - freeze `ThesisState` as compatibility alias only
    - freeze only the downstream permission boundary and the principle that exhausted-to-active reopening requires explicit governed reseed
    - defer the full transition graph and exact priority rank ordering to the later M2 detail freeze. `[owner_decision_option]`
  - effect on current behavior:
    - current positive-path and downstream ticket behavior remain consistent
    - unobserved edge transitions remain compatibility-tolerated, not yet fully normative. `[owner_decision_option]`
  - effect on compatibility:
    - alias compatibility remains intact
    - broader current edge behavior can remain temporarily tolerated while no longer being promoted as the v1.5 truth surface. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - sufficiently unblocks top-level and module-sequencing work for M2/M3/M4/M6
    - still requires a later M2 detail freeze before transition-logic reshaping. `[owner_decision_option]`
  - main risk:
    - some edge transitions remain unresolved and may still need re-ratification before detailed M2 work. `[owner_decision_option]`
- `Option B2`
  - resulting wording:
    - freeze the full legal state family and the canonical rule that only `MISPRICING_WINDOW` / `REPRICING_CONFIRMATION` are ticketable
    - defer both the strict exhausted-to-active reseed wording and the exact legal graph until extra evidence resolves the current mismatch concern. `[owner_decision_option]`
  - effect on current behavior:
    - preserves more compatibility latitude around exhausted-state reopenings
    - downstream ticketability becomes clear even if upstream reseed semantics remain looser. `[owner_decision_option]`
  - effect on compatibility:
    - maximizes temporary compatibility with the current implementation surface
    - leaves reseed semantics partially open. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - unblocks downstream ticketability assumptions
    - still leaves M2 internal-transition upgrade work partially blocked. `[owner_decision_option]`
  - main risk:
    - reseed ambiguity stays alive inside the canonical state machine. `[owner_decision_option]`

#### 3. Deferred with explicit compatibility handling

- resulting wording:
  - defer formal M2 transition freeze
  - keep `EpisodeState` as current outward surface
  - explicitly state that the current legal graph, reseed strictness, and downstream permission matrix remain compatibility behavior only until later ratification. `[owner_decision_option]`
- effect on current behavior:
  - no immediate semantic tightening
  - current implementation continues to define more of the behavior than the frozen docs do. `[owner_decision_option]`
- effect on compatibility:
  - preserves maximum compatibility with current aliases and edge behavior. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks clean M2-driven module upgrade sequencing
  - M3/M4/M6 would continue depending on an under-frozen upstream subject. `[owner_decision_option]`
- main risk:
  - state-machine drift remains unresolved at the core regime-to-episode boundary. `[owner_decision_option]`

#### 4. Rejected; keep compatibility behavior only

- resulting wording:
  - reject the v1.5 M2 freeze proposal
  - retain only the currently documented minimums and tolerate current behavior as non-frozen compatibility behavior. `[owner_decision_option]`
- effect on current behavior:
  - behavior may continue to work, but no owner-ratified v1.5 authority is created for naming, reseed, or ticketability. `[owner_decision_option]`
- effect on compatibility:
  - compatibility remains broad
  - alias and edge behavior remain effectively co-authoritative. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks next-stage M2 module freeze and weakens every downstream dependency that assumes a stable episode subject. `[owner_decision_option]`
- main risk:
  - the core mid-layer subject remains constitutionally unresolved. `[owner_decision_option]`

### E. Recommended option

- Recommended option: `Option B1`. `[recommendation]`
- Reason:
  - it freezes the core owner-critical parts now
  - it avoids over-ratifying the full graph while direct runtime evidence is still incomplete
  - it gives the next module phase a stable canonical subject and ticketability boundary. `[recommendation]`

### F. Owner decision required

- Decide whether to freeze only the stable M2 core now or to ratify the full transition graph now. `[recommendation]`

### G. If accepted, what becomes frozen now

- If `Option A` is selected, frozen now:
  - canonical subject name
  - legal state set
  - legal transition matrix
  - transition priority
  - strict reseed rule
  - downstream permission matrix
  - ticketable-state rule `[owner_decision_option]`
- If `Option B1` is selected, frozen now:
  - canonical subject name
  - legal state set
  - compatibility-only status of `ThesisState`
  - ticketable-state rule
  - explicit governed-reseed principle
  - downstream permission matrix `[owner_decision_option]`
- If `Option B2` is selected, frozen now:
  - canonical subject name
  - legal state set
  - ticketable-state rule `[owner_decision_option]`

### H. If not accepted, what remains unresolved

- Unresolved if `Option C` or `Option D` is selected:
  - exact M2 canonical subject boundary
  - exact exhausted-to-active reseed contract
  - full downstream permission authority
  - which edge transitions are v1.5 truth vs compatibility carry-over `[owner_decision_option]`
- Upgrade blocking effect:
  - `Yes` for M2-driven module freeze
  - `Yes` for any downstream module that needs a frozen ticketability boundary. `[owner_decision_option]`

### I. Compatibility / rollback note

- Temporary compatibility posture if owner does not adopt the full proposal:
  - keep `ThesisState` and `ThesisSnapshot` as aliases
  - keep current broader edge-transition behavior as compatibility only
  - do not describe that behavior as frozen v1.5 truth. `[owner_decision_option]`

## P0-2 M5 blocker / downgrade matrix

### A. Freeze item

- `P0-2` is the blocker-priority, downgrade-priority, and red-gate terminality contract for M5 final gatekeeping. `[from_existing_p0_proposal]`

### B. Current proposed v1.5 freeze

- Current proposal says:
  - M5 must output `red / amber / green` and `none / starter / half`
  - hard blockers dominate downgrade rules
  - `red` may not be manually advanced into M6
  - a concrete blocker and downgrade matrix should be frozen. `[from_existing_p0_proposal]`

### C. Evidence still missing

- Not every single blocker branch has been independently observed in replay output. `[from_current_runtime_behavior]`
- Current evidence gap does not block a narrowed wording that freezes:
  - blocker priority over downgrade
  - red terminality
  - the minimum blocker family needed to protect M6 admission. `[from_current_runtime_behavior]`

### D. Decision options for owner

#### 1. Accepted as v1.5 freeze

- resulting wording:
  - ratify the full current blocker / downgrade matrix as proposed, including the named hard blockers, named downgrade reasons, and the rule that `red` cannot be manually advanced. `[owner_decision_option]`
- effect on current behavior:
  - current M5 behavior becomes the v1.5 reference contract
  - current mixed reason serialization becomes behaviorally subordinate to the frozen blocker-vs-downgrade semantics. `[owner_decision_option]`
- effect on compatibility:
  - existing gate colors and tier labels remain
  - compatibility is limited to serialization shape, not to redefining blocker severity. `[owner_decision_option]`
- effect on upgrade sequencing:
  - fully unblocks M5/M6 and approval workflow sequencing. `[owner_decision_option]`
- main risk:
  - owner would be freezing a fuller edge-condition list than current docs and runtime samples have exhaustively demonstrated. `[owner_decision_option]`

#### 2. Accepted with narrowed wording

- `Option B1`
  - resulting wording:
    - freeze the priority rule that hard blockers dominate downgrades
    - freeze `red` as terminal for downstream ticket admission
    - freeze the minimum blocker family:
      - `regime_invalid`
      - `watchlist_off`
      - `research draft invalid`
      - `event_too_close`
      - `contract_too_close`
      - `deviation unavailable / large`
    - defer the exact edge-blocker taxonomy for `execution_stale`, `spread_too_wide`, and reason-serialization detail. `[owner_decision_option]`
  - effect on current behavior:
    - preserves the core protective gate behavior already visible in current red/amber paths
    - leaves some operational blocker detail under compatibility handling. `[owner_decision_option]`
  - effect on compatibility:
    - current implementation may remain richer than the frozen wording for a while
    - richer behavior is tolerated but not yet treated as the owner-ratified matrix. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - sufficiently unblocks M5/M6 contract sequencing
    - still leaves a later M5 detail-freeze task for edge blockers and audit vocabulary. `[owner_decision_option]`
  - main risk:
    - some lesser blockers may still shift category later. `[owner_decision_option]`
- `Option B2`
  - resulting wording:
    - freeze blocker classes and downgrade classes, but defer the exact enumerated condition list
    - freeze only the principle that `red` blocks, `near` downgrades, and `green` requires no blocker and no downgrade cap. `[owner_decision_option]`
  - effect on current behavior:
    - preserves broad M5 behavior without fully naming every condition
    - leaves more implementation latitude in the edge taxonomy. `[owner_decision_option]`
  - effect on compatibility:
    - maximizes compatibility with the current richer implementation. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - unblocks high-level sequencing
    - may still be too loose for detailed M5 regression freeze later. `[owner_decision_option]`
  - main risk:
    - blocker naming may continue drifting even if blocker priority is frozen. `[owner_decision_option]`

#### 3. Deferred with explicit compatibility handling

- resulting wording:
  - defer formal M5 matrix freeze
  - keep only the currently documented minimum blockers and note that the richer current matrix remains compatibility behavior until later owner ratification. `[owner_decision_option]`
- effect on current behavior:
  - no immediate behavior change
  - implementation remains richer than the frozen contract. `[owner_decision_option]`
- effect on compatibility:
  - broad compatibility is preserved
  - blocker severity continues to be partly implementation-defined. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks clean M5/M6 contract freeze
  - keeps approval workflow and ticket admission partly dependent on unstated behavior. `[owner_decision_option]`
- main risk:
  - later upgrade work can keep reclassifying blockers as warnings or warnings as blockers. `[owner_decision_option]`

#### 4. Rejected; keep compatibility behavior only

- resulting wording:
  - reject the v1.5 M5 freeze proposal
  - retain only the currently documented minimal M5 boundary and tolerate the rest as compatibility behavior. `[owner_decision_option]`
- effect on current behavior:
  - current behavior may still reject or downgrade correctly in practice
  - but owner does not ratify the richer M5 control point as part of v1.5. `[owner_decision_option]`
- effect on compatibility:
  - compatibility remains broad
  - M5 severity categories remain non-authoritative. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks meaningful M5-led upgrade sequencing and weakens M6 admission freeze. `[owner_decision_option]`
- main risk:
  - the final gating contract remains under-owned. `[owner_decision_option]`

### E. Recommended option

- Recommended option: `Option B1`. `[recommendation]`
- Reason:
  - it freezes the minimum blocker grammar required to protect downstream ticketing
  - it does not over-ratify every edge blocker before fuller evidence or audit alignment exists
  - it keeps the key red-terminal contract stable now. `[recommendation]`

### F. Owner decision required

- Decide whether to freeze the minimum blocker family now or to ratify the full enumerated M5 matrix now. `[recommendation]`

### G. If accepted, what becomes frozen now

- If `Option A` is selected, frozen now:
  - legal gate outputs
  - legal suggested tiers
  - full hard-blocker list
  - full downgrade list
  - blocker-priority rule
  - red terminality rule `[owner_decision_option]`
- If `Option B1` is selected, frozen now:
  - legal gate outputs
  - legal suggested tiers
  - blocker-priority rule
  - red terminality rule
  - minimum blocker family
  - downgrade-vs-block distinction `[owner_decision_option]`
- If `Option B2` is selected, frozen now:
  - blocker-priority rule
  - downgrade-class rule
  - red terminality rule `[owner_decision_option]`

### H. If not accepted, what remains unresolved

- Unresolved if `Option C` or `Option D` is selected:
  - which conditions are hard blockers
  - which conditions are downgrade-only
  - whether `red` is operator-advanceable
  - whether missing or invalid upstream artifacts must hard stop M6 `[owner_decision_option]`
- Upgrade blocking effect:
  - `Yes` for M5/M6 contract freeze
  - `Yes` for approval-binding work that depends on `red` terminality. `[owner_decision_option]`

### I. Compatibility / rollback note

- Temporary compatibility posture if owner does not adopt the full proposal:
  - keep current gate colors and tiers
  - keep richer implementation matrix as compatibility behavior only
  - do not describe edge blocker severity as frozen v1.5 truth. `[owner_decision_option]`

## P0-3 M6 admission matrix

### A. Freeze item

- `P0-3` is the minimum admission set, null-ticket boundary, and pending-ticket status contract for M6 execution risk ticket generation. `[from_existing_p0_proposal]`

### B. Current proposed v1.5 freeze

- Current proposal says:
  - M6 may speak only after non-red gate admission and satisfied minimum preconditions
  - otherwise the canonical output is `null ticket`
  - `pending_approval` is a formal ticket status
  - the admission set should explicitly name ticketable episode states and required invalidation fields. `[from_existing_p0_proposal]`

### C. Evidence still missing

- Current runtime evidence covers:
  - `null ticket` before gate approval
  - `pending_approval` after gate approval
  - `approved` after ticket approval
  - `null ticket` on red gate `[from_current_runtime_behavior]`
- Current runtime evidence does not individually replay every specific precondition failure path. `[from_current_runtime_behavior]`
- This evidence gap does not block a narrowed wording that freezes the admission floor and defers final tier-shaping ownership. `[from_current_runtime_behavior]`

### D. Decision options for owner

#### 1. Accepted as v1.5 freeze

- resulting wording:
  - ratify the full proposed admission matrix, null-ticket matrix, `pending_approval` status, and the current M6 authority to cap `half -> starter` under near-event or medium-deviation conditions. `[owner_decision_option]`
- effect on current behavior:
  - current M6 behavior becomes the owner-approved v1.5 execution admission contract. `[owner_decision_option]`
- effect on compatibility:
  - compatibility remains around field shape only
  - ticket existence and pending status become normative. `[owner_decision_option]`
- effect on upgrade sequencing:
  - fully unblocks M6 module freeze and workflow integration. `[owner_decision_option]`
- main risk:
  - owner would be freezing M6’s final tier-shaping authority before fully deciding whether that authority should remain in M6 or migrate upstream. `[owner_decision_option]`

#### 2. Accepted with narrowed wording

- `Option B1`
  - resulting wording:
    - freeze the minimum admission set
    - freeze the null-ticket matrix
    - freeze `pending_approval` as a formal contract status
    - defer the question of whether M6 should permanently own `half -> starter` final capping. `[owner_decision_option]`
  - effect on current behavior:
    - current ticket existence semantics remain stable
    - current tier-capping behavior may continue temporarily as compatibility behavior pending later ownership freeze. `[owner_decision_option]`
  - effect on compatibility:
    - preserves compatibility for the current size-shaping behavior
    - does not force owner to ratify final tier ownership yet. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - sufficiently unblocks M6 admission freeze and workflow integration
    - still requires later refinement on tier-shaping ownership. `[owner_decision_option]`
  - main risk:
    - M5/M6 boundary over final size shaping remains partially open. `[owner_decision_option]`
- `Option B2`
  - resulting wording:
    - freeze only:
      - non-red gate prerequisite
      - non-none approved tier prerequisite
      - ticketable episode-state rule
      - `pending_approval` status
    - defer invalidation-field completeness and the fuller null-ticket matrix. `[owner_decision_option]`
  - effect on current behavior:
    - protects the most visible ticket-existence boundary
    - leaves richer admission detail under compatibility behavior. `[owner_decision_option]`
  - effect on compatibility:
    - maximizes compatibility with the current implementation surface. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - may unblock workflow-status work
    - may still be too loose for full M6 module freeze. `[owner_decision_option]`
  - main risk:
    - admission edge cases remain under-specified. `[owner_decision_option]`

#### 3. Deferred with explicit compatibility handling

- resulting wording:
  - defer formal M6 admission freeze
  - keep current `red forbids ticket` baseline
  - treat the richer admission list and `pending_approval` semantics as compatibility behavior until later ratification. `[owner_decision_option]`
- effect on current behavior:
  - current behavior remains operational
  - M6 continues to speak with more authority than the frozen contract grants. `[owner_decision_option]`
- effect on compatibility:
  - broad compatibility is preserved
  - pending-ticket semantics remain under-owned. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks a clean M6 upgrade sequence
  - keeps workflow-state binding partly provisional. `[owner_decision_option]`
- main risk:
  - execution-ticket existence remains semantically ambiguous. `[owner_decision_option]`

#### 4. Rejected; keep compatibility behavior only

- resulting wording:
  - reject the v1.5 M6 admission proposal
  - retain only the minimal current baseline that red forbids ticketing and that final ticket fields exist. `[owner_decision_option]`
- effect on current behavior:
  - current behavior may still generate tickets successfully
  - but owner does not ratify when the system is canonically allowed to create a ticket. `[owner_decision_option]`
- effect on compatibility:
  - compatibility remains broad
  - ticket admission logic remains primarily implementation-owned. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks detailed M6 module freeze and weakens approval-state ratification. `[owner_decision_option]`
- main risk:
  - the system’s execution object remains under-frozen. `[owner_decision_option]`

### E. Recommended option

- Recommended option: `Option B1`. `[recommendation]`
- Reason:
  - the owner-critical contract is ticket existence, null-ticket boundary, and pending status
  - the current M6 tier-capping ownership question can safely stay narrower for now
  - this gives the workflow a stable execution-admission floor without over-freezing a design boundary that still needs a later owner choice. `[recommendation]`

### F. Owner decision required

- Decide whether to freeze only the M6 admission floor now or also freeze M6 as the permanent owner of final size capping. `[recommendation]`

### G. If accepted, what becomes frozen now

- If `Option A` is selected, frozen now:
  - full minimum admission set
  - full null-ticket matrix
  - `pending_approval`
  - `approved`
  - `rejected`
  - M6 final tier-capping rule `[owner_decision_option]`
- If `Option B1` is selected, frozen now:
  - minimum admission set
  - null-ticket matrix
  - formal pending-ticket status
  - ticketable episode-state rule `[owner_decision_option]`
- If `Option B2` is selected, frozen now:
  - non-red prerequisite
  - non-none tier prerequisite
  - ticketable episode-state rule
  - pending-ticket status `[owner_decision_option]`

### H. If not accepted, what remains unresolved

- Unresolved if `Option C` or `Option D` is selected:
  - when M6 is canonically allowed to speak
  - when a null ticket is mandatory
  - whether pending ticket existence is part of the contract
  - where final size-shaping authority lives `[owner_decision_option]`
- Upgrade blocking effect:
  - `Yes` for M6 module freeze
  - `Yes` for approval-binding work that depends on pending-ticket semantics. `[owner_decision_option]`

### I. Compatibility / rollback note

- Temporary compatibility posture if owner does not adopt the full proposal:
  - keep current `pending_approval` runtime behavior if needed
  - keep current fuller admission logic as compatibility only
  - do not describe those edges as frozen v1.5 truth. `[owner_decision_option]`

## P0-4 approval-state binding

### A. Freeze item

- `P0-4` is the workflow-state, legal-action, and object-existence binding contract across Gate Approval and Ticket Approval. `[from_existing_p0_proposal]`

### B. Current proposed v1.5 freeze

- Current proposal says:
  - approvals are formal workflow states
  - `waiting_gate_approval`, `waiting_ticket_approval`, `ready_for_execution`, and `rejected` are canonical workflow statuses
  - ticket approval is illegal without a ticket
  - red-gate `approve` and `downgrade` are not legal advancing actions
  - one owner choice remains open:
    - whether red with no gate action should be `waiting_gate_approval` or immediate `rejected`. `[from_existing_p0_proposal]`

### C. Evidence still missing

- Current runtime already proves the key approval-state structure:
  - `waiting_gate_approval`
  - `waiting_ticket_approval`
  - `ready_for_execution`
  - `rejected` `[from_current_runtime_behavior]`
- Current runtime also proves a current anomaly:
  - `ticket_approval` can appear while `execution_risk_ticket = null`. `[from_current_runtime_behavior]`
- No additional runtime evidence is required to decide the object-existence rule; the anomaly is already sufficient proof that the rule needs owner ratification. `[from_current_runtime_behavior]`
- Evidence that remains policy-like rather than factual:
  - whether red-with-no-action should be audit-hold or immediate rejection. `[from_current_runtime_behavior]`

### D. Decision options for owner

#### 1. Accepted as v1.5 freeze

- resulting wording:
  - ratify the full approval-state proposal, including the four workflow statuses, strict object-existence binding, illegal ticket approval without a ticket, red-gate non-advancing actions, and an explicit owner choice now on red-with-no-action. `[owner_decision_option]`
- effect on current behavior:
  - current behavior becomes the reference workflow contract except where current loose serialization conflicts with the frozen binding rule. `[owner_decision_option]`
- effect on compatibility:
  - status names remain compatible
  - loose approval serialization becomes compatibility-deprecated rather than co-valid. `[owner_decision_option]`
- effect on upgrade sequencing:
  - fully unblocks workflow-contract and M5/M6 integration freeze. `[owner_decision_option]`
- main risk:
  - owner must commit now on the red-with-no-action semantic branch. `[owner_decision_option]`

#### 2. Accepted with narrowed wording

- `Option B1`
  - resulting wording:
    - freeze the four workflow statuses
    - freeze strict object-existence binding
    - freeze that `ticket_approval` is illegal without a ticket
    - freeze that red-gate `approve` and `downgrade` are non-advancing
    - defer only the choice between `red -> waiting_gate_approval` and `red -> rejected` when no gate action is supplied. `[owner_decision_option]`
  - effect on current behavior:
    - secures the core workflow contract immediately
    - leaves one policy branch explicitly open without weakening the main object-existence rule. `[owner_decision_option]`
  - effect on compatibility:
    - current status names remain compatible
    - current loose serialization can be tolerated temporarily only as compatibility, not as frozen truth. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - sufficiently unblocks workflow and module sequencing
    - later owner choice is still needed for the red/no-action default path. `[owner_decision_option]`
  - main risk:
    - one status-transition branch remains open. `[owner_decision_option]`
- `Option B2`
  - resulting wording:
    - freeze the workflow status set and legal action sets
    - freeze that ticket approval may not advance the workflow without a ticket
    - defer both the red/no-action branch and the strict serialization requirement. `[owner_decision_option]`
  - effect on current behavior:
    - preserves more compatibility with current loose output behavior
    - provides less immediate cleanup authority. `[owner_decision_option]`
  - effect on compatibility:
    - maximizes temporary compatibility with current output shapes. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - unblocks high-level workflow sequencing
    - leaves audit-grade object-existence rigor partially deferred. `[owner_decision_option]`
  - main risk:
    - impossible output combinations may remain tolerated for longer. `[owner_decision_option]`

#### 3. Deferred with explicit compatibility handling

- resulting wording:
  - defer formal approval-state binding
  - keep the current statuses visible
  - explicitly note that status-to-object binding remains compatibility behavior until later ratification. `[owner_decision_option]`
- effect on current behavior:
  - no immediate constraint on loose serialization
  - current anomaly remains tolerated. `[owner_decision_option]`
- effect on compatibility:
  - broad compatibility is preserved
  - workflow contract stays soft. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks a clean workflow freeze and weakens M5/M6 integration semantics. `[owner_decision_option]`
- main risk:
  - the operator-visible workflow remains only partially authoritative. `[owner_decision_option]`

#### 4. Rejected; keep compatibility behavior only

- resulting wording:
  - reject the approval-state binding proposal
  - retain only the fact that approval objects exist, without elevating them into a frozen workflow contract. `[owner_decision_option]`
- effect on current behavior:
  - current workflow may continue functioning
  - but owner does not ratify the workflow state machine as part of v1.5. `[owner_decision_option]`
- effect on compatibility:
  - maximum compatibility with current loose behavior
  - minimum contract authority. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks workflow and operator-contract hardening
  - weakens every approval-dependent module upgrade. `[owner_decision_option]`
- main risk:
  - the human-control layer remains constitutionally ambiguous. `[owner_decision_option]`

### E. Recommended option

- Recommended option: `Option B1`. `[recommendation]`
- Reason:
  - the core approval-state contract is already evident in runtime
  - the only part that still reads like a policy choice rather than an already obvious contract is the red/no-action default branch
  - narrowing only that branch preserves owner choice without reopening the whole workflow state machine. `[recommendation]`

### F. Owner decision required

- Decide whether to freeze the workflow-state machine now while leaving only the red/no-action default branch open, or to postpone the whole approval binding. `[recommendation]`

### G. If accepted, what becomes frozen now

- If `Option A` is selected, frozen now:
  - four workflow statuses
  - legal gate actions
  - legal ticket actions
  - strict object-existence binding
  - illegal ticket approval without ticket
  - explicit red/no-action default rule `[owner_decision_option]`
- If `Option B1` is selected, frozen now:
  - four workflow statuses
  - legal action sets
  - strict object-existence binding
  - illegal ticket approval without ticket
  - red non-advancing rule `[owner_decision_option]`
- If `Option B2` is selected, frozen now:
  - workflow status set
  - legal action sets
  - non-advancing ticket-without-ticket rule `[owner_decision_option]`

### H. If not accepted, what remains unresolved

- Unresolved if `Option C` or `Option D` is selected:
  - whether approvals are workflow state or loose metadata
  - whether impossible approval-object combinations are canonical or merely tolerated
  - whether red is an operator-hold or a terminal contract state `[owner_decision_option]`
- Upgrade blocking effect:
  - `Yes` for workflow hardening
  - `Yes` for clean M5/M6 integration semantics
  - `Yes` for operator-facing audit clarity. `[owner_decision_option]`

### I. Compatibility / rollback note

- Temporary compatibility posture if owner does not adopt the full proposal:
  - keep current status names
  - keep current approval objects
  - treat loose serialization as compatibility only
  - do not describe it as frozen v1.5 workflow truth. `[owner_decision_option]`

## P0-5 fair_value governance + live event baseline

### A. Freeze item

- `P0-5` is the top-level governance role of `fair_value_estimate / fair_value_proxy` and the formal current-version baseline for missing live event metadata. `[from_existing_p0_proposal]`

### B. Current proposed v1.5 freeze

- Current proposal says:
  - `fair_value_estimate` is a required governed research anchor
  - `fair_value_proxy` is the governed downstream derivative and may default-equal `fair_value_estimate`
  - governance fields should include:
    - `owner`
    - `as_of`
    - `stale_after`
    - `thesis_or_regime_binding`
    - `refresh_required_flag`
  - live event missing should currently be treated as `neutral fallback + degraded continue`
  - `EventOverride` remains the only legal live exception object. `[from_existing_p0_proposal]`

### C. Evidence still missing

- Current runtime evidence clearly supports:
  - manual fair-value anchoring
  - default equality of `fair_value_proxy` and `fair_value_estimate`
  - neutral live event fallback when no bridge is present. `[from_current_runtime_behavior]`
- Current runtime evidence does not yet directly demonstrate the proposed governance metadata fields as live contract fields, because they are proposed governance additions rather than current output fields. `[from_current_runtime_behavior]`
- This evidence gap does not block a narrowed wording that freezes the role of fair value and the live-event baseline while deferring the fuller governance metadata schema. `[from_current_runtime_behavior]`

### D. Decision options for owner

#### 1. Accepted as v1.5 freeze

- resulting wording:
  - ratify the full proposal, including fair value as a required governed input, the full governance metadata set, the governed derivative role of `fair_value_proxy`, and the neutral-fallback live event baseline. `[owner_decision_option]`
- effect on current behavior:
  - current manual fair-value and neutral-event behavior become the owner-ratified v1.5 baseline
  - governance metadata becomes a declared contract target immediately. `[owner_decision_option]`
- effect on compatibility:
  - current manual sourcing remains compatible
  - compatibility shrinks around any interpretation that fair value is only a helper field. `[owner_decision_option]`
- effect on upgrade sequencing:
  - fully unblocks fair-value and live-event baseline work for M0-M4 and the next event-activation step. `[owner_decision_option]`
- main risk:
  - owner would be freezing a fuller governance metadata schema than current runtime directly exposes today. `[owner_decision_option]`

#### 2. Accepted with narrowed wording

- `Option B1`
  - resulting wording:
    - freeze `fair_value_estimate` as a required manual research anchor
    - freeze `fair_value_proxy` as the default downstream derivative that may equal `fair_value_estimate`
    - freeze live event missing as `neutral fallback + degraded continue`
    - freeze `EventOverride` as the only legal live event exception object
    - defer the exact governance metadata schema to the later fair-value detail freeze. `[owner_decision_option]`
  - effect on current behavior:
    - current observed behavior stays aligned with the frozen baseline
    - no owner commitment is yet made on the full metadata schema. `[owner_decision_option]`
  - effect on compatibility:
    - preserves current manual anchor behavior cleanly
    - avoids forcing unimplemented metadata into the top-level freeze immediately. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - sufficiently unblocks M0-M4 and live-event baseline sequencing
    - still requires later governance-schema ratification. `[owner_decision_option]`
  - main risk:
    - freshness governance remains partially open. `[owner_decision_option]`
- `Option B2`
  - resulting wording:
    - freeze only the live event baseline and the EventOverride boundary
    - keep fair value at the current documented manual-input wording without elevating it to a full governed anchor yet. `[owner_decision_option]`
  - effect on current behavior:
    - protects the live event baseline
    - leaves fair-value governance more flexible and less frozen. `[owner_decision_option]`
  - effect on compatibility:
    - maximizes compatibility with current fair-value handling
    - minimizes immediate owner commitment on fair-value governance. `[owner_decision_option]`
  - effect on upgrade sequencing:
    - unblocks live-event baseline sequencing
    - leaves fair-value-dependent regime and mispricing upgrades partially exposed. `[owner_decision_option]`
  - main risk:
    - fair-value governance remains too soft for deeper regime/mispricing upgrades. `[owner_decision_option]`

#### 3. Deferred with explicit compatibility handling

- resulting wording:
  - defer formal fair-value governance and live-event baseline freeze
  - explicitly state that the current manual fair-value anchor and neutral live defaults remain compatibility behavior until later ratification. `[owner_decision_option]`
- effect on current behavior:
  - no immediate semantic tightening
  - current behavior remains operational but under-owned. `[owner_decision_option]`
- effect on compatibility:
  - broad compatibility is preserved. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks clean fair-value-dependent and event-baseline-dependent upgrade work
  - may still allow isolated non-fair-value workflow work. `[owner_decision_option]`
- main risk:
  - the top-level mispricing anchor and live event baseline remain ambiguous. `[owner_decision_option]`

#### 4. Rejected; keep compatibility behavior only

- resulting wording:
  - reject the v1.5 fair-value / live-event baseline proposal
  - keep only the current documented minimum that fair value is a manual input and EventOverride is limited in scope. `[owner_decision_option]`
- effect on current behavior:
  - current behavior may continue working
  - but owner does not ratify fair value as a governed anchor or neutral live fallback as the official v1.5 baseline. `[owner_decision_option]`
- effect on compatibility:
  - compatibility remains broad
  - top-level governance remains weak. `[owner_decision_option]`
- effect on upgrade sequencing:
  - blocks fair-value-sensitive and live-event-sensitive upgrade work
  - weakens the foundation for the next event-driven activation step. `[owner_decision_option]`
- main risk:
  - the system’s top-level anchor and current live baseline remain unofficial. `[owner_decision_option]`

### E. Recommended option

- Recommended option: `Option B1`. `[recommendation]`
- Reason:
  - it freezes the owner-critical meaning of fair value and the current live event baseline
  - it does not force owner to ratify a governance metadata schema that current runtime does not yet expose directly
  - it is the smallest freeze that still stabilizes M0-M4 semantics for the next upgrade step. `[recommendation]`

### F. Owner decision required

- Decide whether to freeze the role of fair value and the live-event baseline now, while deferring the exact governance metadata schema, or to defer the whole item. `[recommendation]`

### G. If accepted, what becomes frozen now

- If `Option A` is selected, frozen now:
  - fair value as required governed anchor
  - fair_value_proxy derivative role
  - full proposed governance metadata set
  - neutral live event fallback baseline
  - EventOverride boundary `[owner_decision_option]`
- If `Option B1` is selected, frozen now:
  - fair value as required manual research anchor
  - fair_value_proxy derivative role with default equality allowed
  - neutral live event fallback baseline
  - EventOverride as sole legal live event exception object `[owner_decision_option]`
- If `Option B2` is selected, frozen now:
  - neutral live event fallback baseline
  - EventOverride boundary `[owner_decision_option]`

### H. If not accepted, what remains unresolved

- Unresolved if `Option C` or `Option D` is selected:
  - whether fair value is a governed anchor or a helper
  - whether fair_value_proxy default equality is canonical or accidental
  - whether neutral live fallback is official current-version policy or merely tolerated behavior `[owner_decision_option]`
- Upgrade blocking effect:
  - `Yes` for fair-value-sensitive regime, episode, and mispricing upgrade work
  - `Yes` for the next live event-activation phase
  - `No` for isolated approval-only cleanup. `[owner_decision_option]`

### I. Compatibility / rollback note

- Temporary compatibility posture if owner does not adopt the full proposal:
  - keep manual fair-value input behavior
  - keep current fair_value_proxy default equality as compatibility behavior
  - keep neutral live defaults as tolerated behavior
  - do not describe those as owner-ratified v1.5 truth. `[owner_decision_option]`

## Cross-item dependencies

- `P0-1 -> P0-3`
  - M6 admission depends on which M2 states are canonically ticketable. `[from_existing_p0_proposal]`
- `P0-2 -> P0-3`
  - M6 admission depends on whether M5 red is terminal and which M5 conditions are blockers. `[from_existing_p0_proposal]`
- `P0-2 -> P0-4`
  - approval-state binding depends on whether red-gate `approve` or `downgrade` are legal advancing actions. `[from_existing_p0_proposal]`
- `P0-3 -> P0-4`
  - ticket approval binding depends on whether `pending_approval` is a canonical M6 state. `[from_existing_p0_proposal]`
- `P0-5 -> P0-1 / P0-2 / P0-3`
  - fair-value meaning and live event baseline influence episode semantics, gate semantics, and ticketing semantics indirectly through upstream modules. `[from_existing_p0_proposal]`

## Blocking items still unresolved

- If owner selects `Option C` or `Option D` for `P0-1`, M2-led module upgrade remains blocked. `[owner_decision_option]`
- If owner selects `Option C` or `Option D` for `P0-2`, M5/M6 and approval-contract hardening remain blocked. `[owner_decision_option]`
- If owner selects `Option C` or `Option D` for `P0-3`, M6 module freeze remains blocked. `[owner_decision_option]`
- If owner selects `Option C` or `Option D` for `P0-4`, workflow hardening remains blocked. `[owner_decision_option]`
- If owner selects `Option C` or `Option D` for `P0-5`, fair-value-sensitive and live-event-sensitive upgrade work remains blocked. `[owner_decision_option]`
- If owner adopts the recommended `Option B1` pattern for all five items, the remaining unresolved items are detail-freeze items rather than top-level blockers:
  - full M2 legal graph detail
  - full M5 edge-blocker taxonomy
  - final M6 size-shaping ownership
  - red/no-action default branch
  - fair-value metadata schema. `[recommendation]`

## Recommended next step after ratification

- If owner accepts the recommended narrowed pattern:
  - mark the accepted B1 subsets as frozen v1.5 control-point baseline
  - carry the deferred edge items into the next module-level freeze register
  - then begin module upgrade planning starting with `M2`, `M5`, and `M6`. `[recommendation]`
- If owner instead chooses `Option A` on one or more items:
  - treat those items as fully frozen and remove them from later compatibility debate. `[recommendation]`
- If owner chooses `Option C` or `Option D` on any item:
  - explicitly mark that item as unresolved before module-upgrade sequencing starts
  - do not allow later module work to assume that item is frozen. `[recommendation]`
