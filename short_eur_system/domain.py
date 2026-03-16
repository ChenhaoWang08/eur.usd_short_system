from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class RegimeState(str, Enum):
    SHORT_EUR_FAVORABLE = "short_eur_favorable"
    NEUTRAL = "neutral"
    SHORT_EUR_INVALID = "short_eur_invalid"


class EpisodeState(str, Enum):
    EPISODE_IDLE = "EPISODE_IDLE"
    EVENT_SHOCK = "EVENT_SHOCK"
    POLICY_REPRICING_START = "POLICY_REPRICING_START"
    REPRICING_START = "POLICY_REPRICING_START"
    MISPRICING_WINDOW = "MISPRICING_WINDOW"
    REPRICING_CONFIRMATION = "REPRICING_CONFIRMATION"
    EPISODE_EXHAUSTED = "EPISODE_EXHAUSTED"
    EPISODE_INVALIDATED = "EPISODE_INVALIDATED"


class EpisodeStatus(str, Enum):
    IDLE = "idle"
    CONFIRM = "confirm"
    WEAKEN = "weaken"
    INVALIDATE = "invalidate"


class WatchlistStatus(str, Enum):
    OFF = "off"
    ON = "on"
    HIGH_PRIORITY = "high_priority"


class AlignmentState(str, Enum):
    ALIGNED = "aligned"
    MIXED = "mixed"
    NOT_ALIGNED = "not_aligned"


class DivergenceState(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class IVState(str, Enum):
    SUPPORT = "support"
    NEUTRAL = "neutral"
    NO_SUPPORT = "no_support"


class SignalSupport(str, Enum):
    SUPPORT = "support"
    NEUTRAL = "neutral"
    CONFLICT = "conflict"


class EventProximityState(str, Enum):
    FAR = "far"
    NEAR = "near"
    TOO_CLOSE = "too_close"


class ExpiryProximityState(str, Enum):
    SAFE = "safe"
    NEAR = "near"
    TOO_CLOSE = "too_close"


class GateColor(str, Enum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"


class SuggestedTier(str, Enum):
    NONE = "none"
    STARTER = "starter"
    HALF = "half"


class GateApprovalAction(str, Enum):
    APPROVE = "approve"
    DOWNGRADE = "downgrade"
    REJECT = "reject"


class TicketApprovalAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"


class TicketStatus(str, Enum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class WorkflowStatus(str, Enum):
    WAITING_GATE_APPROVAL = "waiting_gate_approval"
    WAITING_TICKET_APPROVAL = "waiting_ticket_approval"
    READY_FOR_EXECUTION = "ready_for_execution"
    REJECTED = "rejected"


class EventOverrideReasonCode(str, Enum):
    LSEG_CALENDAR_GAP = "LSEG_CALENDAR_GAP"
    LSEG_EVENT_TIME_MISSING = "LSEG_EVENT_TIME_MISSING"
    LSEG_EVENT_METADATA_MISSING = "LSEG_EVENT_METADATA_MISSING"


@dataclass(frozen=True)
class EventOverride:
    enabled: bool
    event_name: str
    event_time_utc: datetime
    hours_to_event: float
    event_bias: float
    source_type: str
    reason_code: EventOverrideReasonCode
    entered_by: str
    entered_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class LSEGResearchSnapshot:
    as_of: datetime
    eurusd_spot: float
    fair_value_estimate: float
    ecb_ois_3m_change_bp: float
    fed_ois_3m_change_bp: float
    ecb_ois_1y_change_bp: float
    fed_ois_1y_change_bp: float
    eu_2y_yield_bp: float
    us_2y_yield_bp: float
    eu_10y_yield_bp: float
    us_10y_yield_bp: float
    eurusd_realized_vol_pct: float
    eurusd_implied_vol_pct: float | None
    event_name: str
    hours_to_event: float
    event_bias: float
    notes: tuple[str, ...] = ()
    signal_object: str = "EUR/USD spot"
    source_tag: str = "LSEG"
    data_mode: str = "replay"
    fetch_log: dict[str, Any] | None = None
    event_override: EventOverride | None = None
    override_log: tuple[dict[str, Any], ...] = ()

    @property
    def eu_us_2y_spread_bp(self) -> float:
        return self.eu_2y_yield_bp - self.us_2y_yield_bp

    @property
    def eu_us_10y_spread_bp(self) -> float:
        return self.eu_10y_yield_bp - self.us_10y_yield_bp

    @property
    def eu_curve_slope_bp(self) -> float:
        return self.eu_10y_yield_bp - self.eu_2y_yield_bp

    @property
    def us_curve_slope_bp(self) -> float:
        return self.us_10y_yield_bp - self.us_2y_yield_bp

    @property
    def front_end_policy_impulse_bp(self) -> float:
        return (
            (self.ecb_ois_3m_change_bp - self.fed_ois_3m_change_bp)
            + (self.ecb_ois_1y_change_bp - self.fed_ois_1y_change_bp)
        ) / 2.0


@dataclass(frozen=True)
class IBKRExecutionSnapshot:
    as_of: datetime
    front_contract: str
    expiry: date
    days_to_expiry: int
    bid: float
    ask: float
    last: float
    bar_open: float
    bar_high: float
    bar_low: float
    bar_close: float
    session_vwap: float
    notes: tuple[str, ...] = ()
    execution_object: str = "EUR futures front contract"
    source_tag: str = "IBKR"
    data_mode: str = "replay"
    fetch_log: dict[str, Any] | None = None

    @property
    def mid_price(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread(self) -> float:
        return self.ask - self.bid


@dataclass(frozen=True)
class CanonicalMarketContext:
    research_snapshot: LSEGResearchSnapshot
    execution_snapshot: IBKRExecutionSnapshot
    signal_object: str
    execution_object: str
    signal_exec_basis: float
    basis_deviation_flag: bool
    basis_threshold: float
    research_stale: bool
    execution_stale: bool
    research_latency_minutes: float
    execution_latency_seconds: float
    runtime_mode: str
    snapshot_assembly_log: dict[str, Any] | None = None


@dataclass(frozen=True)
class EventDriverPack:
    eur_ois_slope: float | None
    usd_ois_slope: float | None
    ois_slope_diff: float | None
    eu_us_2y_spread: float | None
    eu_us_10y_spread: float | None
    eu_curve_slope: float | None
    us_curve_slope: float | None
    curve_confirmation_flag: bool
    iv_complacency_flag: bool
    front_end_policy_driver: float | None
    curve_confirmation_driver: float | None
    long_end_relative_growth_driver: float | None
    volatility_complacency_driver: float | None
    driver_snapshot_summary: str
    driver_strength_score: float | None
    event_name: str | None = None
    event_window_active: bool = False
    reasons: tuple[str, ...] = ()

    @property
    def front_end_alignment(self) -> bool:
        return (self.front_end_policy_driver or 0.0) >= 0.60

    @property
    def curve_confirmation(self) -> bool:
        return self.curve_confirmation_flag

    @property
    def front_end_spread_impulse_bp(self) -> float:
        return self.ois_slope_diff or 0.0

    @property
    def curve_score(self) -> float:
        return self.curve_confirmation_driver or 0.0

    @property
    def volatility_score(self) -> float:
        return self.volatility_complacency_driver or 0.0

    @property
    def euro_bearish_score(self) -> float:
        return self.driver_strength_score or 0.0


@dataclass(frozen=True)
class RegimeDecision:
    regime_state: RegimeState
    regime_confidence: float | None
    regime_version_id: str
    regime_start_time: datetime
    regime_half_life_hint: datetime | None
    regime_break_conditions: tuple[str, ...]
    regime_refresh_reason: str
    regime_summary_auto: str
    regime_change_log: tuple[dict[str, Any], ...] = ()
    previous_regime_state: RegimeState | None = None

    @property
    def state(self) -> RegimeState:
        return self.regime_state


@dataclass(frozen=True)
class EpisodeSnapshot:
    episode_state: EpisodeState
    episode_status: EpisodeStatus
    dominant_driver: str | None
    dominant_driver_confidence: float | None
    next_catalyst: str | None
    episode_version_id: str
    episode_expiry_hint: datetime
    state_transition_reason: str
    episode_parent_regime_id: str
    state_transition_log: tuple[dict[str, Any], ...] = ()
    episode_reseed_eligible: bool = False
    episode_reseed_reason: str | None = None
    override_applied: bool = False
    previous_state: EpisodeState | None = None

    @property
    def state(self) -> EpisodeState:
        return self.episode_state

    @property
    def conviction_score(self) -> float:
        return self.dominant_driver_confidence or 0.0

    @property
    def invalidation_flag(self) -> bool:
        return self.episode_status == EpisodeStatus.INVALIDATE

    @property
    def rationale(self) -> tuple[str, ...]:
        return (self.state_transition_reason,)

    @property
    def thesis_state(self) -> EpisodeState:
        return self.episode_state

    @property
    def thesis_status(self) -> EpisodeStatus:
        return self.episode_status

    @property
    def thesis_version_id(self) -> str:
        return self.episode_version_id

    @property
    def thesis_expiry_hint(self) -> datetime:
        return self.episode_expiry_hint


@dataclass(frozen=True)
class WatchlistItem:
    fair_value_proxy: float
    price_vs_signal_gap: float
    mispricing_score: float
    mispricing_entry_threshold: float
    mispricing_exit_threshold: float
    watchlist_time_decay: str
    watchlist_status: WatchlistStatus
    entry_reference_zone_research: dict[str, float] | None
    watchlist_note_auto: str
    regime_alignment_state: AlignmentState
    episode_alignment_state: AlignmentState
    divergence_state: DivergenceState
    iv_state: IVState
    window_generation_reason: str | None = None
    window_decay_reason: str | None = None
    window_reseed_flag: bool = False
    reasons: tuple[str, ...] = ()

    @property
    def status(self) -> WatchlistStatus:
        return self.watchlist_status

    @property
    def alignment_state(self) -> AlignmentState:
        return self.episode_alignment_state

    @property
    def spot_fair_value_gap(self) -> float:
        return self.price_vs_signal_gap

    @property
    def spot_fair_value_gap_bps(self) -> float:
        return (self.price_vs_signal_gap / self.fair_value_proxy) * 10000 if self.fair_value_proxy else 0.0

    @property
    def watch_zone_low(self) -> float | None:
        if self.entry_reference_zone_research is None:
            return None
        return self.entry_reference_zone_research["low"]

    @property
    def watch_zone_high(self) -> float | None:
        if self.entry_reference_zone_research is None:
            return None
        return self.entry_reference_zone_research["high"]


@dataclass(frozen=True)
class ResearchRiskTemplate:
    research_entry_zone: dict[str, float] | None
    research_invalidation_price: float | None
    research_invalidation: str | None
    episode_invalidation: str | None
    regime_invalidation: str | None
    event_invalidation: str | None
    research_soft_target: float | None
    ticket_validity_window: dict[str, datetime] | None
    research_rr_estimate: float | None
    event_risk_note: str
    draft_confidence: str
    is_valid: bool
    notes: tuple[str, ...] = ()

    @property
    def entry_reference_spot(self) -> float | None:
        if self.research_entry_zone is None:
            return None
        return (self.research_entry_zone["low"] + self.research_entry_zone["high"]) / 2.0

    @property
    def stop_reference_spot(self) -> float | None:
        return self.research_invalidation_price

    @property
    def target_reference_spot(self) -> float | None:
        return self.research_soft_target

    @property
    def risk_reward_ratio(self) -> float | None:
        return self.research_rr_estimate

    @property
    def invalidation_triggers(self) -> tuple[str, ...]:
        return tuple(
            trigger
            for trigger in (
                self.research_invalidation,
                self.episode_invalidation,
                self.regime_invalidation,
                self.event_invalidation,
            )
            if trigger is not None
        )

    @property
    def thesis_invalidation(self) -> str | None:
        return self.episode_invalidation


@dataclass(frozen=True)
class GatekeepingDecision:
    ta_signal: SignalSupport
    price_action_signal: SignalSupport
    live_vs_research_deviation: float | None
    gate_downgrade_rule_result: str
    event_proximity_rule_result: EventProximityState
    overall_gate: GateColor
    suggested_tier: SuggestedTier
    gate_conflict_flag: bool
    final_gate_note_auto: str
    trend_support_state: SignalSupport
    deviation_state: DivergenceState
    event_proximity_state: EventProximityState
    expiry_proximity_state: ExpiryProximityState
    reasons: tuple[str, ...] = ()
    manual_gate_required: bool = True

    @property
    def color(self) -> GateColor:
        return self.overall_gate


@dataclass(frozen=True)
class GateApproval:
    action: GateApprovalAction
    approved_tier: SuggestedTier | None = None
    comment: str = ""


@dataclass(frozen=True)
class TicketApproval:
    action: TicketApprovalAction
    comment: str = ""


@dataclass(frozen=True)
class ExecutionRiskTicket:
    execution_symbol: str
    parent_regime_id: str
    episode_version_id: str
    entry_zone_final: dict[str, float]
    hard_stop_final: float
    soft_target_final: float
    position_tier: SuggestedTier
    starter_size_hint: str | None
    price_invalidation: str
    episode_invalidation: str
    regime_invalidation: str
    event_invalidation: str
    time_stop: str
    event_hold_rule: str
    pre_event_reduce_rule: str
    post_event_add_rule: str
    contract_continuity_note: str | None
    roll_attention_flag: bool
    reentry_allowed_after_exhaustion: bool
    trade_ticket_final: str
    gate_color: GateColor
    status: TicketStatus
    execution_signal: str = "manual_only"
    deviation_state: DivergenceState | None = None
    trend_support_state: SignalSupport | None = None
    event_proximity_state: EventProximityState | None = None
    notes: tuple[str, ...] = ()

    @property
    def contract(self) -> str:
        return self.execution_symbol

    @property
    def tier(self) -> SuggestedTier:
        return self.position_tier

    @property
    def thesis_invalidation(self) -> str:
        return self.episode_invalidation


@dataclass(frozen=True)
class AuditEntry:
    recorded_at: datetime
    module: str
    summary: str
    payload: dict[str, Any]


@dataclass
class WorkflowResult:
    status: WorkflowStatus
    market_context: CanonicalMarketContext
    event_driver_pack: EventDriverPack
    regime_decision: RegimeDecision
    episode_snapshot: EpisodeSnapshot
    watchlist_item: WatchlistItem
    research_risk_template: ResearchRiskTemplate
    gatekeeping_decision: GatekeepingDecision
    gate_approval: GateApproval | None
    execution_risk_ticket: ExecutionRiskTicket | None
    ticket_approval: TicketApproval | None
    audit_trail: tuple[AuditEntry, ...] = field(default_factory=tuple)
    stage_snapshots: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def thesis_snapshot(self) -> EpisodeSnapshot:
        return self.episode_snapshot

    def rollback_to(self, stage_name: str) -> dict[str, Any]:
        if stage_name not in self.stage_snapshots:
            raise KeyError(f"Unknown stage snapshot: {stage_name}")
        return deepcopy(self.stage_snapshots[stage_name])


ThesisState = EpisodeState
ThesisStatus = EpisodeStatus
ThesisSnapshot = EpisodeSnapshot
