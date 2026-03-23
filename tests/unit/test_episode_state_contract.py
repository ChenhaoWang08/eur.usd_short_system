from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

from short_eur_system import (
    EpisodeState,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    ThesisState,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine, ThesisStateMachine
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine
from short_eur_system.serialization import to_serializable


def _sample_lseg(**overrides) -> LSEGResearchSnapshot:
    payload = {
        "as_of": datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        "eurusd_spot": 1.0820,
        "fair_value_estimate": 1.0685,
        "ecb_ois_3m_change_bp": -18.0,
        "fed_ois_3m_change_bp": 4.0,
        "ecb_ois_1y_change_bp": -22.0,
        "fed_ois_1y_change_bp": 2.0,
        "eu_2y_yield_bp": 185.0,
        "us_2y_yield_bp": 380.0,
        "eu_10y_yield_bp": 220.0,
        "us_10y_yield_bp": 395.0,
        "eurusd_realized_vol_pct": 7.2,
        "eurusd_implied_vol_pct": 8.6,
    }
    payload.update(overrides)
    return LSEGResearchSnapshot(**payload)


def _sample_ibkr(**overrides) -> IBKRExecutionSnapshot:
    payload = {
        "as_of": datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        "front_contract": "6EM6",
        "expiry": date(2026, 6, 15),
        "days_to_expiry": 92,
        "bid": 1.0830,
        "ask": 1.0831,
        "last": 1.0830,
        "bar_open": 1.0845,
        "bar_high": 1.0848,
        "bar_low": 1.0829,
        "bar_close": 1.0830,
        "session_vwap": 1.0838,
    }
    payload.update(overrides)
    return IBKRExecutionSnapshot(**payload)


def _build_episode(
    *,
    config: WorkflowConfig | None = None,
    previous_state: EpisodeState | None = None,
    research_snapshot: LSEGResearchSnapshot | None = None,
    execution_snapshot: IBKRExecutionSnapshot | None = None,
):
    config = config or WorkflowConfig()
    context = DataAdapterLayer(config).run(
        research_snapshot or _sample_lseg(),
        execution_snapshot or _sample_ibkr(),
    )
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(
        context,
        driver_pack,
        regime,
        valuation_output,
        previous_state=previous_state,
    )
    return context, driver_pack, regime, episode


def test_episode_snapshot_contract_shape_exposes_legality_and_permission_surface() -> None:
    _, _, _, episode = _build_episode(previous_state=EpisodeState.POLICY_REPRICING_START)

    assert episode.inferred_state == EpisodeState.MISPRICING_WINDOW
    assert episode.transition_legal is True
    assert episode.transition_rule_applied == "allowed_transition"
    assert episode.downstream_permission is not None
    assert episode.downstream_permission.observable is True
    assert episode.downstream_permission.draftable is True
    assert episode.downstream_permission.ticketable is True
    assert episode.ticketable_state is True


def test_episode_state_restriction_marks_non_ticketable_progression_states() -> None:
    _, _, _, episode = _build_episode(previous_state=EpisodeState.EPISODE_IDLE)

    assert episode.episode_state == EpisodeState.EVENT_SHOCK
    assert episode.transition_rule_applied == "sequenced_progression_cap"
    assert episode.ticketable_state is False
    assert episode.downstream_permission is not None
    assert episode.downstream_permission.draftable is True
    assert episode.downstream_permission.ticketable is False


def test_exhausted_to_active_revival_is_blocked_without_explicit_reseed() -> None:
    config = WorkflowConfig(enable_episode_reseed=False)
    _, _, _, episode = _build_episode(
        config=config,
        previous_state=EpisodeState.EPISODE_EXHAUSTED,
    )

    assert episode.inferred_state == EpisodeState.MISPRICING_WINDOW
    assert episode.episode_state == EpisodeState.EPISODE_EXHAUSTED
    assert episode.transition_legal is False
    assert episode.transition_rule_applied == "blocked_exhausted_reseed_required"
    assert episode.ticketable_state is False


def test_exhausted_episode_can_legally_reseed_when_conditions_are_met() -> None:
    _, _, _, episode = _build_episode(previous_state=EpisodeState.EPISODE_EXHAUSTED)

    assert episode.episode_reseed_eligible is True
    assert episode.episode_state == EpisodeState.MISPRICING_WINDOW
    assert episode.transition_legal is True
    assert episode.transition_rule_applied == "reseed_reopen"
    assert episode.ticketable_state is True


def test_thesis_compatibility_surfaces_stay_intact() -> None:
    _, _, _, episode = _build_episode(previous_state=EpisodeState.POLICY_REPRICING_START)
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )

    assert ThesisState is EpisodeState
    assert ThesisStateMachine is EpisodeStateMachine
    assert episode.thesis_state == episode.episode_state
    assert result.thesis_snapshot is result.episode_snapshot


def test_episode_snapshot_is_replay_visible_with_legality_and_permission_fields() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["episode_snapshot"]["transition_legal"] is True
    assert serialized["episode_snapshot"]["ticketable_state"] is True
    assert serialized["episode_snapshot"]["downstream_permission"]["ticketable"] is True
    assert (
        serialized["stage_snapshots"]["M2 Episode State Machine"]["state_transition_log"][0]["event_type"]
        == "episode_state_transition_log"
    )


def test_episode_state_machine_uses_canonical_valuation_output_not_valuation_context_sidecar() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    baseline = EpisodeStateMachine(config).run(
        context,
        driver_pack,
        regime,
        valuation_output,
        previous_state=EpisodeState.POLICY_REPRICING_START,
    )
    assert context.valuation_context is not None
    remapped_context = replace(
        context,
        valuation_context=replace(
            context.valuation_context,
            fair_value_estimate=0.95,
            source_type="manual_input",
        ),
    )
    remapped = EpisodeStateMachine(config).run(
        remapped_context,
        driver_pack,
        regime,
        valuation_output,
        previous_state=EpisodeState.POLICY_REPRICING_START,
    )

    assert baseline.episode_state == remapped.episode_state
    assert baseline.state_transition_reason == remapped.state_transition_reason
