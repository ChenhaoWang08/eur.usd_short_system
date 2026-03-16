from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from short_eur_system.contracts import (
    ContractValidationError,
    DataProvenance,
    DriverPack,
    EpisodeState,
    ErrorState,
    ExecutionSnapshot,
    FreshnessFlag,
    RegimeDecision,
    SignalSnapshot,
    SourceTag,
)


def _provenance(source_tag: SourceTag = SourceTag.LSEG) -> DataProvenance:
    return DataProvenance(
        source_tag=source_tag,
        timestamp=datetime(2026, 3, 15, 8, 30, tzinfo=timezone.utc),
        freshness_flag=FreshnessFlag.FRESH,
    )


def test_provenance_rejects_non_utc_timestamp() -> None:
    with pytest.raises(ContractValidationError):
        DataProvenance(
            source_tag=SourceTag.LSEG,
            timestamp=datetime(
                2026,
                3,
                15,
                16,
                30,
                tzinfo=timezone(timedelta(hours=8)),
            ),
            freshness_flag=FreshnessFlag.FRESH,
        )


def test_signal_snapshot_requires_fixed_object_and_some_curve_data() -> None:
    snapshot = SignalSnapshot(
        provenance=_provenance(),
        error_state=ErrorState(),
        signal_spot_eurusd=1.0820,
        eur_ois_3m=2.15,
    )

    assert snapshot.signal_object.value == "EURUSD_spot"
    assert snapshot.signal_spot_eurusd == 1.0820


def test_signal_snapshot_requires_iv_in_live_mode() -> None:
    with pytest.raises(ContractValidationError):
        SignalSnapshot(
            provenance=_provenance(),
            error_state=ErrorState(),
            signal_spot_eurusd=1.0820,
            eur_ois_3m=2.15,
            runtime_mode="live",
        )


def test_signal_snapshot_rejects_all_missing_ois_and_curve_fields() -> None:
    with pytest.raises(ContractValidationError):
        SignalSnapshot(
            provenance=_provenance(),
            error_state=ErrorState(),
            signal_spot_eurusd=1.0820,
        )


def test_execution_snapshot_enforces_exec_symbol_and_fixed_object() -> None:
    snapshot = ExecutionSnapshot(
        provenance=_provenance(SourceTag.IBKR),
        error_state=ErrorState(),
        exec_symbol_front="6EM6",
        exec_last=1.0830,
        front_expiry=date(2026, 6, 15),
        days_to_expiry=92,
    )

    assert snapshot.execution_object.value == "EUR_futures_front"
    assert snapshot.basis_deviation_flag is False


def test_driver_pack_requires_summary_even_in_degraded_mode() -> None:
    pack = DriverPack(
        provenance=_provenance(SourceTag.DERIVED),
        error_state=ErrorState(error_code="STALE_SIGNAL_DATA", degraded_mode=True),
        driver_snapshot_summary="Driver pack degraded because signal data is stale.",
        curve_confirmation_flag=False,
        iv_complacency_flag=False,
    )

    assert pack.error_state.degraded_mode is True
    assert pack.driver_snapshot_summary


def test_regime_decision_requires_core_metadata_and_non_empty_breaks() -> None:
    regime = RegimeDecision(
        provenance=_provenance(SourceTag.DERIVED),
        error_state=ErrorState(),
        regime_state="short_eur_favorable",
        regime_version_id="regime-20260315-001",
        regime_start_time=datetime(2026, 3, 15, 8, 30, tzinfo=timezone.utc),
        regime_refresh_reason="Drivers still favor short EUR.",
        regime_summary_auto="Regime remains favorable.",
        regime_break_conditions=["policy differential reverses"],
    )

    assert regime.regime_confidence is None
    assert regime.regime_break_conditions == ["policy differential reverses"]


def test_episode_state_requires_core_metadata_and_default_log_shape() -> None:
    episode = EpisodeState(
        provenance=_provenance(SourceTag.DERIVED),
        error_state=ErrorState(),
        episode_state="MISPRICING_WINDOW",
        episode_status="confirm",
        episode_version_id="episode-20260315-001",
        episode_expiry_hint=datetime(2026, 3, 16, 8, 30, tzinfo=timezone.utc),
        state_transition_reason="New regime-aware mispricing window is active.",
        episode_parent_regime_id="regime-20260315-001",
    )

    assert episode.override_applied is False
    assert episode.state_transition_log == []
    assert episode.episode_reseed_eligible is False


def test_episode_state_rejects_empty_transition_log_items() -> None:
    with pytest.raises(ContractValidationError):
        EpisodeState(
            provenance=_provenance(SourceTag.DERIVED),
            error_state=ErrorState(),
            episode_state="REPRICING_CONFIRMATION",
            episode_status="confirm",
            episode_version_id="episode-20260315-002",
            episode_expiry_hint=datetime(2026, 3, 16, 8, 30, tzinfo=timezone.utc),
            state_transition_reason="Price is confirming the episode.",
            episode_parent_regime_id="regime-20260315-001",
            state_transition_log=[{}],
        )
