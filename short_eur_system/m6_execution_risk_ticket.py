from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    ExecutionRiskTicket,
    GatekeepingDecision,
    ResearchRiskTemplate,
    SuggestedTier,
    TicketStatus,
)


class ExecutionRiskTicketEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        gatekeeping_decision: GatekeepingDecision,
        approved_tier: SuggestedTier,
        research_risk_template: ResearchRiskTemplate,
    ) -> ExecutionRiskTicket:
        execution = context.execution_snapshot
        basis = context.signal_exec_basis
        entry_price = execution.bid
        stop_price = research_risk_template.stop_reference_spot + basis
        target_price = research_risk_template.target_reference_spot + basis

        risk_per_contract = max(
            0.0,
            (stop_price - entry_price) * self.config.contract_multiplier,
        )
        reward_per_contract = max(
            0.0,
            (entry_price - target_price) * self.config.contract_multiplier,
        )
        suggested_contracts = (
            int(self.config.risk_budget_usd // risk_per_contract)
            if risk_per_contract > 0
            else 0
        )
        risk_reward_ratio = (
            reward_per_contract / risk_per_contract if risk_per_contract > 0 else 0.0
        )

        notes: list[str] = [
            "Ticket is generated for manual execution only.",
            f"Spot risk template was translated using basis = {basis:.5f}.",
        ]
        if suggested_contracts == 0:
            notes.append("Per-contract risk exceeds the configured budget; manual override is required.")

        return ExecutionRiskTicket(
            contract=execution.front_contract,
            expiry=execution.expiry,
            direction="SHORT",
            entry_price=entry_price,
            entry_band_low=execution.bid,
            entry_band_high=execution.ask,
            stop_price=stop_price,
            target_price=target_price,
            risk_per_contract_usd=risk_per_contract,
            reward_per_contract_usd=reward_per_contract,
            risk_reward_ratio=risk_reward_ratio,
            suggested_contracts=suggested_contracts,
            contract_multiplier=self.config.contract_multiplier,
            tier=approved_tier,
            gate_color=gatekeeping_decision.color,
            status=TicketStatus.PENDING_APPROVAL,
            basis_used=basis,
            notes=tuple(notes),
        )
