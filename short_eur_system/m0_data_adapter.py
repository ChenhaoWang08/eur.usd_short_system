from __future__ import annotations

from datetime import datetime

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, IBKRExecutionSnapshot, LSEGResearchSnapshot


class DataAdapterLayer:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        now: datetime | None = None,
    ) -> CanonicalMarketContext:
        reference_now = now or max(research_snapshot.as_of, execution_snapshot.as_of)
        research_latency_minutes = max(
            0.0,
            (reference_now - research_snapshot.as_of).total_seconds() / 60,
        )
        execution_latency_seconds = max(
            0.0,
            (reference_now - execution_snapshot.as_of).total_seconds(),
        )
        signal_exec_basis = execution_snapshot.mid_price - research_snapshot.eurusd_spot
        basis_deviation_flag = abs(signal_exec_basis) >= self.config.basis_alert_threshold

        return CanonicalMarketContext(
            research_snapshot=research_snapshot,
            execution_snapshot=execution_snapshot,
            signal_object=research_snapshot.signal_object,
            execution_object=execution_snapshot.execution_object,
            signal_exec_basis=signal_exec_basis,
            basis_deviation_flag=basis_deviation_flag,
            basis_threshold=self.config.basis_alert_threshold,
            research_stale=research_latency_minutes >= self.config.research_stale_after_minutes,
            execution_stale=execution_latency_seconds >= self.config.execution_stale_after_seconds,
            research_latency_minutes=research_latency_minutes,
            execution_latency_seconds=execution_latency_seconds,
        )
