# [V1.5][M0][PR-6A] M0 Event Removal Readout

## Changes applied

### Domain boundary
- Removed `CanonicalMarketContext.event_context`.
- Removed `EventContext` from domain contract.

### M0 assembly path
- Deleted `DataAdapterLayer._build_event_context()`.
- Removed all `event_context` assembly wiring from:
  - normal M0 path
  - M0 execution-contract blocking path
  - M0 required-live-IV blocking path

### M0 metadata / posture
- Removed event-specific warnings and fallback annotations.
- Removed event bridge debug payload (`event_context_bridge`).
- Updated bridge posture freeze map: `event_context` no longer appears as an active bridge surface.

### Snapshot / provenance impacts
- `snapshot_assembly_log` no longer serializes `event_context`.
- `m0_contract.provenance` no longer stores event bridge status/override metadata.

## Result
M0 now emits canonical+compatibility surfaces without any event sidecar or bridge path.
