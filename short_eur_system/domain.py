from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class ThesisState(str, Enum):
    NEUTRAL = "neutral"
    MONITORING = "monitoring"
    ACTIVE_SHORT = "active_short"
    CONVICTION_SHORT = "conviction_short"
    INVALIDATED = "invalidated"


class WatchlistStatus(str, Enum):
    PASSIVE = "passive"
    ACTIVE = "active"
    ARMED = "armed"


class GateColor(str, Enum):
    RED = "red"
    AMBER = "amber"
    GREEN = "green"


class SuggestedTier(str, Enum):
    NO_TRADE = "no_trade"
    TIER_3 = "tier_3"
    TIER_2 = "tier_2"
    TIER_1 = "tier_1"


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

    @property
    def eu_us_2y_spread_bp(self) -> float:
        return self.eu_2y_yield_bp - self.us_2y_yield_bp

    @property
    def eu_us_10y_spread_bp(self) -> float:
        return self.eu_10y_yield_bp - self.us_10y_yield_bp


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


@dataclass(frozen=True)
class EventDriverPack:
    event_name: str
    event_window_active: bool
    front_end_spread_impulse_bp: float
    front_end_alignment: bool
    curve_confirmation: bool
    front_end_score: float
    curve_score: float
    volatility_score: float
    event_bias_score: float
    euro_bearish_score: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class ThesisSnapshot:
    state: ThesisState
    previous_state: ThesisState
    conviction_score: float
    invalidation_flag: bool
    rationale: tuple[str, ...] = ()


@dataclass(frozen=True)
class WatchlistItem:
    status: WatchlistStatus
    mispricing_score: float
    spot_fair_value_gap: float
    spot_fair_value_gap_bps: float
    watch_zone_low: float
    watch_zone_high: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResearchRiskTemplate:
    entry_reference_spot: float
    stop_reference_spot: float
    target_reference_spot: float
    risk_reward_ratio: float
    holding_horizon_days: int
    max_loss_bps: float
    invalidation_triggers: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class GatekeepingDecision:
    color: GateColor
    suggested_tier: SuggestedTier
    gate_score: float
    timing_ready: bool
    technical_alignment: bool
    price_action_alignment: bool
    basis_deviation_flag: bool
    reasons: tuple[str, ...] = ()
    manual_gate_required: bool = True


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
    contract: str
    expiry: date
    direction: str
    entry_price: float
    entry_band_low: float
    entry_band_high: float
    stop_price: float
    target_price: float
    risk_per_contract_usd: float
    reward_per_contract_usd: float
    risk_reward_ratio: float
    suggested_contracts: int
    contract_multiplier: int
    tier: SuggestedTier
    gate_color: GateColor
    status: TicketStatus
    basis_used: float
    execution_signal: str = "manual_only"
    notes: tuple[str, ...] = ()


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
    thesis_snapshot: ThesisSnapshot
    watchlist_item: WatchlistItem
    research_risk_template: ResearchRiskTemplate
    gatekeeping_decision: GatekeepingDecision
    gate_approval: GateApproval | None
    execution_risk_ticket: ExecutionRiskTicket | None
    ticket_approval: TicketApproval | None
    audit_trail: tuple[AuditEntry, ...] = field(default_factory=tuple)
    stage_snapshots: dict[str, dict[str, Any]] = field(default_factory=dict)

    def rollback_to(self, stage_name: str) -> dict[str, Any]:
        if stage_name not in self.stage_snapshots:
            raise KeyError(f"Unknown stage snapshot: {stage_name}")
        return deepcopy(self.stage_snapshots[stage_name])
