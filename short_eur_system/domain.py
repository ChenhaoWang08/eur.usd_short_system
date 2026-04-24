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


@dataclass(frozen=True)
class LSEGResearchSnapshot:
    as_of: datetime
    eurusd_spot: float
    fair_value_estimate: float | None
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
    notes: tuple[str, ...] = ()
    signal_object: str = "EUR/USD spot"
    source_tag: str = "LSEG"
    data_mode: str = "replay"
    fetch_log: dict[str, Any] | None = None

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
class ResearchMarketSnapshot:
    as_of: datetime
    eurusd_spot: float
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
    signal_object: str = "EUR/USD spot"
    source_tag: str = "LSEG"
    data_mode: str = "replay"
    fetch_log: dict[str, Any] | None = None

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
class ValuationContext:
    # Compatibility bridge only; this sidecar is not a canonical decision input.
    fair_value_estimate: float | None
    availability_status: str
    source_reference: str
    source_type: str
    compatibility_only: bool = True
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MetadataContext:
    contract_version: str
    serialization_shape: str
    runtime_owner: str
    observability_owner: str
    provider_diagnostics: dict[str, Any]
    provider_warnings: tuple[str, ...]
    provider_notes: tuple[str, ...]
    fetch_logs: dict[str, Any]
    snapshot_assembly_logs: dict[str, Any]
    fallback_annotations: tuple[dict[str, Any], ...]
    source_debug_payloads: dict[str, Any]
    migrated_legacy_surfaces: tuple[str, ...]
    bridge_posture: dict[str, dict[str, Any]]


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
    candidate_contracts: tuple[dict[str, Any], ...] = ()
    contract_selection_mode: str = "legacy_front_contract"
    selected_contract: str | None = None
    selected_contract_expiry: date | None = None
    execution_contract_status: str = "eligible"
    roll_rule_applied: str = "legacy_front_contract_selected"
    live_quote_available: bool = True
    bid_ask_snapshot_available: bool = True
    quote_reference_type: str = "live_bid_ask"
    quote_quality_status: str = "live"
    fallback_applied: bool = False
    fallback_reason: str | None = None
    execution_price_reference: str = "bid_ask_mid"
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
class M0ContractSurface:
    contract_version: str
    admission_status: str
    admission_eligible: bool
    blocker_status: str
    blocker_code: str | None
    blocker_reason: str | None
    blocker_payload: dict[str, Any] | None
    freshness_status: str
    freshness_evidence: dict[str, Any]
    provenance: dict[str, Any]


@dataclass(frozen=True)
class CanonicalMarketContext:
    research_market_snapshot: ResearchMarketSnapshot
    execution_market_snapshot: IBKRExecutionSnapshot
    integrity_contract: M0ContractSurface | None
    # Sidecar compatibility surface retained for replay/audit only.
    valuation_context: ValuationContext | None
    metadata_context: MetadataContext | None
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
    research_snapshot: ResearchMarketSnapshot
    execution_snapshot: IBKRExecutionSnapshot
    m0_contract: M0ContractSurface | None = None
    snapshot_assembly_log: dict[str, Any] | None = None


@dataclass(frozen=True)
class RatesRelativeFairValueOutput:
    contract_version: str
    fair_value_estimate: float | None
    fair_value_band_low: float | None
    fair_value_band_high: float | None
    mispricing_gap: float | None
    mispricing_zscore: float | None
    mispricing_state: str
    model_confidence: float | None
    model_version: str
    feature_snapshot: dict[str, float | None]
    coefficient_snapshot: dict[str, float | str]
    estimation_window: str
    fallback_applied: bool
    fallback_reason: str | None
    availability_status: str
    source_reference: str
    freshness_status: str
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class M1EvidenceSurface:
    contract_version: str
    layer_role: str
    conclusion_ownership: str
    evidence_inputs: dict[str, Any]
    normalized_evidence: dict[str, Any]
    aggregate_evidence_strength: float | None
    support_signals: tuple[str, ...]
    weakness_signals: tuple[str, ...]
    uncertainty_flags: tuple[str, ...]
    legacy_semantic_leakage_fields: tuple[str, ...] = ()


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
    reasons: tuple[str, ...] = ()
    evidence_contract: M1EvidenceSurface | None = None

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
class RegimeDecisionContract:
    contract_version: str
    decision_owner: str
    downstream_boundary: str
    decision_state: RegimeState
    evidence_inputs: dict[str, Any]
    evidence_trace: dict[str, Any]
    confidence_trace: dict[str, Any]
    ambiguity_flags: tuple[str, ...]
    insufficiency_flags: tuple[str, ...]
    conflict_flags: tuple[str, ...]
    provenance: dict[str, Any]
    legacy_presentation_fields: tuple[str, ...] = ()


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
    decision_contract: RegimeDecisionContract | None = None

    @property
    def state(self) -> RegimeState:
        return self.regime_state


@dataclass(frozen=True)
class EpisodePermissionSurface:
    observable: bool
    draftable: bool
    ticketable: bool


@dataclass(frozen=True)
class EpisodeSnapshot:
    episode_state: EpisodeState
    episode_status: EpisodeStatus
    dominant_driver: str | None
    dominant_driver_confidence: float | None
    episode_version_id: str
    episode_expiry_hint: datetime
    state_transition_reason: str
    episode_parent_regime_id: str
    state_transition_log: tuple[dict[str, Any], ...] = ()
    episode_reseed_eligible: bool = False
    episode_reseed_reason: str | None = None
    override_applied: bool = False
    previous_state: EpisodeState | None = None
    inferred_state: EpisodeState | None = None
    transition_legal: bool = True
    transition_rule_applied: str | None = None
    downstream_permission: EpisodePermissionSurface | None = None
    ticketable_state: bool = False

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
class TacticalFairValueProxy:
    contract_version: str
    proxy_value: float | None
    valuation_mode: str
    availability_status: str
    freshness_status: str
    fallback_triggered: bool
    source_reference: str
    derivation_note: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SetupQualificationContract:
    contract_version: str
    setup_state: str
    watchlist_state: str
    setup_tier: str
    qualification_reason: str
    qualification_blockers: tuple[str, ...]
    qualification_downgrades: tuple[str, ...]
    mispricing_significance: str
    valuation_alignment: str
    entry_readiness_state: str
    setup_regime_state: str
    setup_regime_confidence: float | None
    regime_valuation_alignment_state: str
    alignment_reason: str
    alignment_blocker: str | None
    alignment_downgrade: str | None
    legacy_fields_retained: tuple[str, ...] = ()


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
    tactical_fair_value_proxy: TacticalFairValueProxy | None = None
    setup_contract: SetupQualificationContract | None = None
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
class ExecutionReferenceZone:
    contract_version: str
    zone_bounds: dict[str, float] | None
    availability_status: str
    freshness_status: str
    derivation_mode: str
    legacy_mapping_applied: bool
    source_reference: str
    derivation_note: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RiskTemplateContract:
    contract_version: str
    entry_reference_zone: dict[str, float] | None
    invalidation_rule: dict[str, Any]
    target_reference: float | None
    expected_reversion_path: str
    validity_window: dict[str, datetime] | None
    risk_reward_estimate: float | None
    template_quality_state: str
    template_missing_fields: tuple[str, ...]
    legacy_fields_retained: tuple[str, ...] = ()
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResearchRiskTemplate:
    research_entry_zone: dict[str, float] | None
    research_invalidation_price: float | None
    research_invalidation: str | None
    episode_invalidation: str | None
    regime_invalidation: str | None
    research_soft_target: float | None
    ticket_validity_window: dict[str, datetime] | None
    research_rr_estimate: float | None
    template_context_note: str
    draft_confidence: str
    is_valid: bool
    execution_reference_zone: ExecutionReferenceZone | None = None
    risk_template_contract: RiskTemplateContract | None = None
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
            )
            if trigger is not None
        )

    @property
    def thesis_invalidation(self) -> str | None:
        return self.episode_invalidation


@dataclass(frozen=True)
class GateDecisionContract:
    contract_version: str
    decision_owner: str
    blocker_reasons: tuple[str, ...]
    downgrade_reasons: tuple[str, ...]
    informational_annotations: tuple[str, ...]
    anomaly_flags: tuple[str, ...]
    precedence_trace: tuple[str, ...]
    deviation_measure_status: str
    base_gate: GateColor
    base_tier: SuggestedTier
    final_gate: GateColor
    final_tier: SuggestedTier
    approval_recommendation: str | None = None
    gate_confidence: float | None = None
    gate_summary: str | None = None
    legacy_fields_retained: tuple[str, ...] = ()


@dataclass(frozen=True)
class GatekeepingDecision:
    ta_signal: SignalSupport
    price_action_signal: SignalSupport
    live_vs_research_deviation: float | None
    gate_downgrade_rule_result: str
    overall_gate: GateColor
    suggested_tier: SuggestedTier
    gate_conflict_flag: bool
    final_gate_note_auto: str
    trend_support_state: SignalSupport
    deviation_state: DivergenceState
    expiry_proximity_state: ExpiryProximityState
    decision_contract: GateDecisionContract | None = None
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
class TicketAdmissionContract:
    contract_version: str
    admission_owner: str
    admission_eligible: bool
    admission_outcome: str
    minimum_admission_set: tuple[str, ...]
    satisfied_conditions: tuple[str, ...]
    non_admissible_reasons: tuple[str, ...]
    upstream_gate_color: GateColor
    upstream_suggested_tier: SuggestedTier
    pending_approval_formalized: bool
    pending_approval_semantics: str | None
    next_legal_actions: tuple[str, ...]
    legacy_fields_retained: tuple[str, ...] = ()


@dataclass(frozen=True)
class TicketabilityContract:
    contract_version: str
    ticketability_owner: str
    draftable_state: bool
    ticketable_state: bool
    draft_blockers: tuple[str, ...]
    ticket_blockers: tuple[str, ...]
    ticket_payload: dict[str, Any] | None
    approval_handoff_state: str
    current_gate_state: GateColor
    legacy_fields_retained: tuple[str, ...] = ()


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
    time_stop: str
    contract_continuity_note: str | None
    roll_attention_flag: bool
    reentry_allowed_after_exhaustion: bool
    trade_ticket_final: str
    gate_color: GateColor
    status: TicketStatus
    admission_contract: TicketAdmissionContract | None = None
    ticketability_contract: TicketabilityContract | None = None
    execution_signal: str = "manual_only"
    deviation_state: DivergenceState | None = None
    trend_support_state: SignalSupport | None = None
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
class WorkflowBindingContract:
    contract_version: str
    workflow_owner: str
    current_state: WorkflowStatus
    next_legal_actions: tuple[str, ...]
    legal_action_matrix: tuple[tuple[str, tuple[str, ...]], ...]
    applied_actions: tuple[str, ...]
    illegal_action_attempts: tuple[str, ...]
    transition_trace: tuple[str, ...]
    rejection_reason: str | None
    legacy_fields_retained: tuple[str, ...] = ()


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
    valuation_output: RatesRelativeFairValueOutput | None
    event_driver_pack: EventDriverPack
    regime_decision: RegimeDecision
    episode_snapshot: EpisodeSnapshot
    watchlist_item: WatchlistItem
    research_risk_template: ResearchRiskTemplate
    gatekeeping_decision: GatekeepingDecision
    gate_approval: GateApproval | None
    execution_risk_ticket: ExecutionRiskTicket | None
    ticket_approval: TicketApproval | None
    workflow_contract: WorkflowBindingContract | None = None
    structured_logs: tuple[dict[str, Any], ...] = field(default_factory=tuple)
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
