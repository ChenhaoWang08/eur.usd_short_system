# [V1.5][M0][PR-6A] Event Historical Cleanup Readout

## Historical-only policy
PR-6A freezes all event artifacts as historical evidence only.

## Applied historical cleanup
- Event runtime bridge and consumer paths removed from active code.
- Event-focused docs are explicitly marked historical-only (see top-of-file banner updates):
  - `docs/event_default_lineage_readout.md`
  - `docs/event_removal_readout.md`
- Replay fixtures may still carry legacy `event_*` keys, but loader/runtime no longer uses them for decision logic.

## Active chain statement
Current active chain is event-free for M0->M6 runtime decisions; historical event artifacts are retained only for audit/backtrace.
