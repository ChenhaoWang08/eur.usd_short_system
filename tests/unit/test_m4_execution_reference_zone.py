from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from short_eur_system import (
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
from short_eur_system.m4_research_risk_template import ResearchRiskTemplateEngine
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine
from short_eur_system.runtime_errors import WorkflowRuntimeError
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


def _build_chain(research_snapshot: LSEGResearchSnapshot):
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(research_snapshot, _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    return config, context, valuation_output, driver_pack, regime, episode, watchlist


def test_m4_execution_reference_zone_contract_is_present_on_standard_path() -> None:
    config, context, valuation_output, _, regime, episode, watchlist = _build_chain(_sample_lseg())

    draft = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)

    assert draft.execution_reference_zone is not None
    assert draft.execution_reference_zone.contract_version == "m4.v1"
    assert draft.execution_reference_zone.availability_status == "derived"
    assert draft.execution_reference_zone.derivation_mode == "legacy_watchlist_zone_mapped"
    assert draft.execution_reference_zone.source_reference == "watchlist_item.entry_reference_zone_research"
    assert draft.research_entry_zone == draft.execution_reference_zone.zone_bounds
    assert draft.risk_template_contract is not None
    assert draft.risk_template_contract.contract_version == "m4_risk.v1"
    assert draft.risk_template_contract.template_quality_state == "complete"


def test_m4_consumes_m3_canonical_tactical_proxy_for_soft_target_when_available() -> None:
    config, context, valuation_output, _, regime, episode, watchlist = _build_chain(_sample_lseg())
    remapped_watchlist = replace(
        watchlist,
        tactical_fair_value_proxy=replace(watchlist.tactical_fair_value_proxy, proxy_value=0.99),
    )
    remapped_valuation_output = replace(valuation_output, fair_value_estimate=0.99)

    draft = ResearchRiskTemplateEngine(config).run(
        context,
        remapped_watchlist,
        regime,
        episode,
        remapped_valuation_output,
    )

    assert draft.execution_reference_zone is not None
    assert draft.research_soft_target == 0.99


def test_m4_missing_zone_stays_explicit_missingness_and_invalid_draft() -> None:
    config, context, valuation_output, _, regime, episode, watchlist = _build_chain(_sample_lseg())
    missing_zone_watchlist = replace(watchlist, entry_reference_zone_research=None)

    draft = ResearchRiskTemplateEngine(config).run(
        context,
        missing_zone_watchlist,
        regime,
        episode,
        valuation_output,
    )

    assert draft.execution_reference_zone is not None
    assert draft.execution_reference_zone.availability_status == "missing"
    assert draft.execution_reference_zone.zone_bounds is None
    assert draft.research_entry_zone is None
    assert draft.is_valid is False
    assert "execution_reference_zone=missing" in draft.notes[1]
    assert draft.risk_template_contract is not None
    assert draft.risk_template_contract.template_quality_state == "missing_dependency"
    assert "execution_reference_zone_missing" in draft.risk_template_contract.template_missing_fields


def test_m4_live_missing_iv_serializes_blocked_execution_reference_zone() -> None:
    config, context, valuation_output, _, regime, episode, watchlist = _build_chain(_sample_lseg())
    blocked_context = replace(
        context,
        research_snapshot=replace(
            context.research_snapshot,
            eurusd_implied_vol_pct=None,
            data_mode="live",
        ),
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        ResearchRiskTemplateEngine(config).run(blocked_context, watchlist, regime, episode, valuation_output)

    blocked_zone = exc_info.value.payload["execution_reference_zone"]
    assert blocked_zone["contract_version"] == "m4.v1"
    assert blocked_zone["availability_status"] == "blocked"
    assert blocked_zone["derivation_mode"] == "blocked_live_iv_missing"


def test_m4_execution_reference_zone_is_replay_visible_in_workflow_output() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["research_risk_template"]["execution_reference_zone"]["contract_version"] == "m4.v1"
    assert (
        serialized["stage_snapshots"]["M4 Research Risk Template"]["execution_reference_zone"]["availability_status"]
        == "derived"
    )


def test_m4_blocks_legacy_sidecar_valuation_inputs_from_canonical_target_path() -> None:
    config, context, valuation_output, _, regime, episode, watchlist = _build_chain(_sample_lseg())
    assert watchlist.tactical_fair_value_proxy is not None
    assert context.valuation_context is not None
    legacy_like_watchlist = replace(
        watchlist,
        tactical_fair_value_proxy=replace(
            watchlist.tactical_fair_value_proxy,
            proxy_value=0.95,
            availability_status="fallback",
            fallback_triggered=True,
        ),
    )
    legacy_like_output = replace(
        valuation_output,
        fair_value_estimate=0.95,
        availability_status="fallback",
        fallback_applied=True,
    )
    remapped_context = replace(
        context,
        valuation_context=replace(
            context.valuation_context,
            fair_value_estimate=0.95,
            source_type="manual_input",
        ),
    )

    draft = ResearchRiskTemplateEngine(config).run(
        remapped_context,
        legacy_like_watchlist,
        regime,
        episode,
        legacy_like_output,
    )

    daily_sigma = remapped_context.research_snapshot.eurusd_spot * (
        remapped_context.research_snapshot.eurusd_realized_vol_pct / 100.0
    ) / (252 ** 0.5)
    canonical_fallback_target = remapped_context.research_snapshot.eurusd_spot - (
        daily_sigma * config.target_sigma_multiplier
    )
    assert round(draft.research_soft_target, 8) == round(canonical_fallback_target, 8)
    assert draft.research_soft_target != 0.95
