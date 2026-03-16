from __future__ import annotations

from datetime import datetime

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, IBKRExecutionSnapshot, LSEGResearchSnapshot
from .runtime_errors import WorkflowRuntimeError


class DataAdapterLayer:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        now: datetime | None = None,
    ) -> CanonicalMarketContext:
        if research_snapshot.data_mode == "live" and research_snapshot.eurusd_implied_vol_pct is None:
            raise WorkflowRuntimeError(
                module_name="M0 Data Adapter Layer",
                source_tag="LSEG",
                error_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
                error_message="Live research snapshot is missing required EUR/USD implied vol.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "configured_ric": (
                        None
                        if research_snapshot.fetch_log is None
                        else research_snapshot.fetch_log.get("configured_eurusd_iv_ric")
                    ),
                    "fetch_mode": research_snapshot.data_mode,
                    "reason": "required live IV field is null at M0 boundary",
                },
            )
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
        runtime_mode = (
            research_snapshot.data_mode
            if research_snapshot.data_mode == execution_snapshot.data_mode
            else "mixed"
        )
        snapshot_assembly_log = {
            "adapter_name": "M0 Data Adapter Layer",
            "signal_object": research_snapshot.signal_object,
            "execution_object": execution_snapshot.execution_object,
            "signal_exec_basis": signal_exec_basis,
            "basis_deviation_flag": basis_deviation_flag,
            "basis_threshold": self.config.basis_alert_threshold,
            "research_stale": research_latency_minutes >= self.config.research_stale_after_minutes,
            "execution_stale": execution_latency_seconds >= self.config.execution_stale_after_seconds,
            "research_latency_minutes": research_latency_minutes,
            "execution_latency_seconds": execution_latency_seconds,
            "mode": runtime_mode,
        }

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
            runtime_mode=runtime_mode,
            snapshot_assembly_log=snapshot_assembly_log,
        )
