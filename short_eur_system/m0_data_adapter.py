from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    M0ContractSurface,
    MetadataContext,
    ResearchMarketSnapshot,
    ValuationContext,
)
from .runtime_errors import WorkflowRuntimeError
from .serialization import to_serializable

_QUOTE_FALLBACK_BLOCKING_ERROR = "M0_QUOTE_FALLBACK_POLICY_BLOCKING"
_QUOTE_FALLBACK_DEGRADED_CODE = "M0_QUOTE_FALLBACK_METADATA_ONLY"
_CANONICAL_REPLAY_FALLBACK_TYPES = frozenset({"historical_bar_close"})


class DataAdapterLayer:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        now: datetime | None = None,
    ) -> CanonicalMarketContext:
        research_market_snapshot = self._build_research_market_snapshot(research_snapshot)
        valuation_context = self._build_valuation_context(research_snapshot)
        execution_snapshot = self._build_execution_market_snapshot(execution_snapshot)
        reference_now = now or max(research_snapshot.as_of, execution_snapshot.as_of)
        research_latency_minutes = max(
            0.0,
            (reference_now - research_snapshot.as_of).total_seconds() / 60,
        )
        execution_latency_seconds = max(
            0.0,
            (reference_now - execution_snapshot.as_of).total_seconds(),
        )
        runtime_mode = (
            research_snapshot.data_mode
            if research_snapshot.data_mode == execution_snapshot.data_mode
            else "mixed"
        )
        quote_fallback_policy = self._quote_fallback_policy(
            execution_snapshot=execution_snapshot,
            runtime_mode=runtime_mode,
        )
        research_stale = research_latency_minutes >= self.config.research_stale_after_minutes
        execution_stale = execution_latency_seconds >= self.config.execution_stale_after_seconds
        signal_exec_basis = execution_snapshot.mid_price - research_snapshot.eurusd_spot
        basis_deviation_flag = abs(signal_exec_basis) >= self.config.basis_alert_threshold

        execution_status_block = self._execution_contract_block_payload(execution_snapshot)
        if execution_status_block is not None:
            blocker_contract = self._build_m0_contract(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                runtime_mode=runtime_mode,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                research_stale=research_stale,
                execution_stale=execution_stale,
                admission_status="blocked",
                admission_eligible=False,
                blocker_status="blocking",
                blocker_code="M0_EXECUTION_CONTRACT_STATUS_BLOCKING",
                blocker_reason=execution_status_block["reason"],
                blocker_payload=execution_status_block["payload"],
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
            )
            blocker_snapshot_assembly_log = self._build_snapshot_assembly_log(
                research_market_snapshot=research_market_snapshot,
                execution_market_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_object=research_snapshot.signal_object,
                execution_object=execution_snapshot.execution_object,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
            )
            blocker_metadata_context = self._build_metadata_context(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
                snapshot_assembly_log=blocker_snapshot_assembly_log,
            )
            blocker_snapshot_assembly_log = {
                **blocker_snapshot_assembly_log,
                "metadata_context_contract_version": blocker_metadata_context.contract_version,
            }
            raise WorkflowRuntimeError(
                module_name="M0 Data Adapter Layer",
                source_tag="IBKR",
                error_code="M0_EXECUTION_CONTRACT_STATUS_BLOCKING",
                error_message=execution_status_block["reason"],
                blocking=True,
                degraded_mode=False,
                payload={
                    **execution_status_block["payload"],
                    "aborted_at_m0": True,
                    "m0_contract": to_serializable(blocker_contract),
                    "metadata_context": to_serializable(blocker_metadata_context),
                    "snapshot_assembly_log": blocker_snapshot_assembly_log,
                },
            )

        quote_fallback_block = self._quote_fallback_block_payload(
            execution_snapshot=execution_snapshot,
            quote_fallback_policy=quote_fallback_policy,
        )
        if quote_fallback_block is not None:
            blocker_contract = self._build_m0_contract(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                runtime_mode=runtime_mode,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                research_stale=research_stale,
                execution_stale=execution_stale,
                admission_status="blocked",
                admission_eligible=False,
                blocker_status="blocking",
                blocker_code=_QUOTE_FALLBACK_BLOCKING_ERROR,
                blocker_reason=quote_fallback_block["reason"],
                blocker_payload=quote_fallback_block["payload"],
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
            )
            blocker_snapshot_assembly_log = self._build_snapshot_assembly_log(
                research_market_snapshot=research_market_snapshot,
                execution_market_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_object=research_snapshot.signal_object,
                execution_object=execution_snapshot.execution_object,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
            )
            blocker_metadata_context = self._build_metadata_context(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_exec_basis=signal_exec_basis,
                basis_deviation_flag=basis_deviation_flag,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
                snapshot_assembly_log=blocker_snapshot_assembly_log,
            )
            blocker_snapshot_assembly_log = {
                **blocker_snapshot_assembly_log,
                "metadata_context_contract_version": blocker_metadata_context.contract_version,
            }
            raise WorkflowRuntimeError(
                module_name="M0 Data Adapter Layer",
                source_tag="IBKR",
                error_code=_QUOTE_FALLBACK_BLOCKING_ERROR,
                error_message=quote_fallback_block["reason"],
                blocking=True,
                degraded_mode=False,
                payload={
                    **quote_fallback_block["payload"],
                    "aborted_at_m0": True,
                    "m0_contract": to_serializable(blocker_contract),
                    "metadata_context": to_serializable(blocker_metadata_context),
                    "snapshot_assembly_log": blocker_snapshot_assembly_log,
                },
            )

        if research_snapshot.data_mode == "live" and research_snapshot.eurusd_implied_vol_pct is None:
            blocker_contract = self._build_m0_contract(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                runtime_mode=runtime_mode,
                signal_exec_basis=None,
                basis_deviation_flag=None,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                research_stale=research_stale,
                execution_stale=execution_stale,
                admission_status="blocked",
                admission_eligible=False,
                blocker_status="blocking",
                blocker_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
                blocker_reason="Live research snapshot is missing required EUR/USD implied vol.",
                blocker_payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "configured_ric": (
                        None
                        if research_snapshot.fetch_log is None
                        else research_snapshot.fetch_log.get("configured_eurusd_iv_ric")
                    ),
                    "fetch_mode": research_snapshot.data_mode,
                    "reason": "required live IV field is null at M0 boundary",
                },
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
            )
            blocker_snapshot_assembly_log = self._build_snapshot_assembly_log(
                research_market_snapshot=research_market_snapshot,
                execution_market_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_object=research_snapshot.signal_object,
                execution_object=execution_snapshot.execution_object,
                signal_exec_basis=None,
                basis_deviation_flag=None,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
            )
            blocker_metadata_context = self._build_metadata_context(
                research_snapshot=research_snapshot,
                execution_snapshot=execution_snapshot,
                valuation_context=valuation_context,
                quote_fallback_policy=quote_fallback_policy,
                m0_contract=blocker_contract,
                signal_exec_basis=None,
                basis_deviation_flag=None,
                research_stale=research_stale,
                execution_stale=execution_stale,
                research_latency_minutes=research_latency_minutes,
                execution_latency_seconds=execution_latency_seconds,
                runtime_mode=runtime_mode,
                snapshot_assembly_log=blocker_snapshot_assembly_log,
            )
            blocker_snapshot_assembly_log = {
                **blocker_snapshot_assembly_log,
                "metadata_context_contract_version": blocker_metadata_context.contract_version,
            }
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
                    "aborted_at_m0": True,
                    "fetch_mode": research_snapshot.data_mode,
                    "reason": "required live IV field is null at M0 boundary",
                    "m0_contract": to_serializable(blocker_contract),
                    "metadata_context": to_serializable(blocker_metadata_context),
                    "snapshot_assembly_log": blocker_snapshot_assembly_log,
                },
            )
        m0_contract = self._build_m0_contract(
            research_snapshot=research_snapshot,
            execution_snapshot=execution_snapshot,
            runtime_mode=runtime_mode,
            signal_exec_basis=signal_exec_basis,
            basis_deviation_flag=basis_deviation_flag,
            research_latency_minutes=research_latency_minutes,
            execution_latency_seconds=execution_latency_seconds,
            research_stale=research_stale,
            execution_stale=execution_stale,
            admission_status=(
                "degraded"
                if quote_fallback_policy["policy_action"] == "metadata_only"
                else "eligible"
            ),
            admission_eligible=True,
            blocker_status=(
                "degraded"
                if quote_fallback_policy["policy_action"] == "metadata_only"
                else "clear"
            ),
            blocker_code=(
                _QUOTE_FALLBACK_DEGRADED_CODE
                if quote_fallback_policy["policy_action"] == "metadata_only"
                else None
            ),
            blocker_reason=(
                quote_fallback_policy["policy_reason"]
                if quote_fallback_policy["policy_action"] == "metadata_only"
                else None
            ),
            blocker_payload=(
                self._quote_fallback_policy_payload(
                    execution_snapshot=execution_snapshot,
                    quote_fallback_policy=quote_fallback_policy,
                )
                if quote_fallback_policy["policy_action"] == "metadata_only"
                else None
            ),
            valuation_context=valuation_context,
            quote_fallback_policy=quote_fallback_policy,
        )
        snapshot_assembly_log = self._build_snapshot_assembly_log(
            research_market_snapshot=research_market_snapshot,
            execution_market_snapshot=execution_snapshot,
            valuation_context=valuation_context,
            quote_fallback_policy=quote_fallback_policy,
            m0_contract=m0_contract,
            signal_object=research_snapshot.signal_object,
            execution_object=execution_snapshot.execution_object,
            signal_exec_basis=signal_exec_basis,
            basis_deviation_flag=basis_deviation_flag,
            research_stale=research_stale,
            execution_stale=execution_stale,
            research_latency_minutes=research_latency_minutes,
            execution_latency_seconds=execution_latency_seconds,
            runtime_mode=runtime_mode,
        )
        metadata_context = self._build_metadata_context(
            research_snapshot=research_snapshot,
            execution_snapshot=execution_snapshot,
            valuation_context=valuation_context,
            quote_fallback_policy=quote_fallback_policy,
            m0_contract=m0_contract,
            signal_exec_basis=signal_exec_basis,
            basis_deviation_flag=basis_deviation_flag,
            research_stale=research_stale,
            execution_stale=execution_stale,
            research_latency_minutes=research_latency_minutes,
            execution_latency_seconds=execution_latency_seconds,
            runtime_mode=runtime_mode,
            snapshot_assembly_log=snapshot_assembly_log,
        )
        snapshot_assembly_log = {
            **snapshot_assembly_log,
            "metadata_context_contract_version": metadata_context.contract_version,
        }

        return CanonicalMarketContext(
            research_market_snapshot=research_market_snapshot,
            execution_market_snapshot=execution_snapshot,
            integrity_contract=m0_contract,
            valuation_context=valuation_context,
            metadata_context=metadata_context,
            signal_object=research_snapshot.signal_object,
            execution_object=execution_snapshot.execution_object,
            signal_exec_basis=signal_exec_basis,
            basis_deviation_flag=basis_deviation_flag,
            basis_threshold=self.config.basis_alert_threshold,
            research_stale=research_stale,
            execution_stale=execution_stale,
            research_latency_minutes=research_latency_minutes,
            execution_latency_seconds=execution_latency_seconds,
            runtime_mode=runtime_mode,
            research_snapshot=research_market_snapshot,
            execution_snapshot=execution_snapshot,
            m0_contract=m0_contract,
            snapshot_assembly_log=snapshot_assembly_log,
        )

    def _build_m0_contract(
        self,
        *,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        runtime_mode: str,
        signal_exec_basis: float | None,
        basis_deviation_flag: bool | None,
        research_latency_minutes: float,
        execution_latency_seconds: float,
        research_stale: bool,
        execution_stale: bool,
        admission_status: str,
        admission_eligible: bool,
        blocker_status: str,
        blocker_code: str | None,
        blocker_reason: str | None,
        blocker_payload: dict[str, object] | None,
        valuation_context: ValuationContext | None,
        quote_fallback_policy: dict[str, Any],
    ) -> M0ContractSurface:
        freshness_status = self._freshness_status(
            research_stale=research_stale,
            execution_stale=execution_stale,
        )
        return M0ContractSurface(
            contract_version="m0.v1",
            admission_status=admission_status,
            admission_eligible=admission_eligible,
            blocker_status=blocker_status,
            blocker_code=blocker_code,
            blocker_reason=blocker_reason,
            blocker_payload=blocker_payload,
            freshness_status=freshness_status,
            freshness_evidence={
                "research_status": "stale" if research_stale else "fresh",
                "execution_status": "stale" if execution_stale else "fresh",
                "research_latency_minutes": research_latency_minutes,
                "execution_latency_seconds": execution_latency_seconds,
                "research_stale_after_minutes": self.config.research_stale_after_minutes,
                "execution_stale_after_seconds": self.config.execution_stale_after_seconds,
            },
            provenance={
                "research_source_tag": research_snapshot.source_tag,
                "execution_source_tag": execution_snapshot.source_tag,
                "research_data_mode": research_snapshot.data_mode,
                "execution_data_mode": execution_snapshot.data_mode,
                "runtime_mode": runtime_mode,
                "research_as_of": research_snapshot.as_of,
                "execution_as_of": execution_snapshot.as_of,
                "research_fetch_log_present": research_snapshot.fetch_log is not None,
                "execution_fetch_log_present": execution_snapshot.fetch_log is not None,
                "research_fetch_adapter": (
                    None
                    if research_snapshot.fetch_log is None
                    else research_snapshot.fetch_log.get("adapter_name")
                ),
                "execution_fetch_adapter": (
                    None
                    if execution_snapshot.fetch_log is None
                    else execution_snapshot.fetch_log.get("adapter_name")
                ),
                "signal_exec_basis": signal_exec_basis,
                "basis_deviation_flag": basis_deviation_flag,
                "basis_threshold": self.config.basis_alert_threshold,
                "valuation_context_status": (
                    None if valuation_context is None else valuation_context.availability_status
                ),
                "valuation_context_source_type": (
                    None if valuation_context is None else valuation_context.source_type
                ),
                "selected_contract": execution_snapshot.selected_contract,
                "selected_contract_expiry": execution_snapshot.selected_contract_expiry,
                "days_to_expiry": execution_snapshot.days_to_expiry,
                "execution_contract_status": execution_snapshot.execution_contract_status,
                "roll_rule_applied": execution_snapshot.roll_rule_applied,
                "quote_reference_type": execution_snapshot.quote_reference_type,
                "quote_quality_status": execution_snapshot.quote_quality_status,
                "quote_fallback_applied": execution_snapshot.fallback_applied,
                "quote_fallback_reason": execution_snapshot.fallback_reason,
                "quote_fallback_policy_scope": quote_fallback_policy["policy_scope"],
                "quote_fallback_policy_classification": quote_fallback_policy["classification"],
                "quote_fallback_canonical_execution_allowed": quote_fallback_policy[
                    "canonical_execution_reference_allowed"
                ],
                "quote_fallback_policy_action": quote_fallback_policy["policy_action"],
            },
        )

    def _build_snapshot_assembly_log(
        self,
        *,
        research_market_snapshot: ResearchMarketSnapshot,
        execution_market_snapshot: IBKRExecutionSnapshot,
        valuation_context: ValuationContext | None,
        quote_fallback_policy: dict[str, Any],
        m0_contract: M0ContractSurface | None,
        signal_object: str,
        execution_object: str,
        signal_exec_basis: float | None,
        basis_deviation_flag: bool | None,
        research_stale: bool,
        execution_stale: bool,
        research_latency_minutes: float,
        execution_latency_seconds: float,
        runtime_mode: str,
    ) -> dict[str, Any]:
        return {
            "adapter_name": "M0 Data Adapter Layer",
            "signal_object": signal_object,
            "execution_object": execution_object,
            "signal_exec_basis": signal_exec_basis,
            "basis_deviation_flag": basis_deviation_flag,
            "basis_threshold": self.config.basis_alert_threshold,
            "research_stale": research_stale,
            "execution_stale": execution_stale,
            "research_latency_minutes": research_latency_minutes,
            "execution_latency_seconds": execution_latency_seconds,
            "mode": runtime_mode,
            "research_market_snapshot": to_serializable(research_market_snapshot),
            "execution_market_snapshot": to_serializable(execution_market_snapshot),
            "valuation_context": to_serializable(valuation_context),
            "quote_fallback_policy": quote_fallback_policy,
            "m0_contract": to_serializable(m0_contract),
        }

    def _build_metadata_context(
        self,
        *,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        valuation_context: ValuationContext | None,
        quote_fallback_policy: dict[str, Any],
        m0_contract: M0ContractSurface | None,
        signal_exec_basis: float | None,
        basis_deviation_flag: bool | None,
        research_stale: bool,
        execution_stale: bool,
        research_latency_minutes: float,
        execution_latency_seconds: float,
        runtime_mode: str,
        snapshot_assembly_log: dict[str, Any],
    ) -> MetadataContext:
        research_fetch_log = research_snapshot.fetch_log
        execution_fetch_log = execution_snapshot.fetch_log
        warnings: list[str] = []
        warnings.extend(
            f"research_missing_field:{field_name}"
            for field_name in (research_fetch_log or {}).get("missing_fields") or ()
        )
        warnings.extend(
            f"execution_missing_field:{field_name}"
            for field_name in (execution_fetch_log or {}).get("missing_fields") or ()
        )
        if research_stale:
            warnings.append("research_stale")
        if execution_stale:
            warnings.append("execution_stale")
        if basis_deviation_flag:
            warnings.append("basis_deviation_flag")
        if execution_snapshot.fallback_applied:
            warnings.append("execution_quote_fallback_applied")
        if quote_fallback_policy["policy_action"] == "metadata_only":
            warnings.append("execution_quote_fallback_metadata_only")
        if quote_fallback_policy["classification"] == "allowed_canonical_replay_reference":
            warnings.append("execution_quote_fallback_canonical_replay_exception")
        if valuation_context is None or valuation_context.availability_status != "provided":
            warnings.append("valuation_context_missing")

        fallback_annotations: list[dict[str, Any]] = []
        if execution_snapshot.fallback_applied:
            fallback_annotations.append(
                {
                    "annotation_type": "execution_quote_fallback",
                    "source_surface": "execution_snapshot",
                    "fallback_reason": execution_snapshot.fallback_reason,
                    "quote_reference_type": execution_snapshot.quote_reference_type,
                    "quote_quality_status": execution_snapshot.quote_quality_status,
                    "policy_scope": quote_fallback_policy["policy_scope"],
                    "policy_classification": quote_fallback_policy["classification"],
                    "canonical_execution_reference_allowed": quote_fallback_policy[
                        "canonical_execution_reference_allowed"
                    ],
                    "policy_action": quote_fallback_policy["policy_action"],
                }
            )
        if valuation_context is not None:
            fallback_annotations.append(
                {
                    "annotation_type": "valuation_context_bridge",
                    "source_surface": "valuation_context",
                    "availability_status": valuation_context.availability_status,
                    "source_type": valuation_context.source_type,
                    "source_reference": valuation_context.source_reference,
                    "compatibility_only": valuation_context.compatibility_only,
                }
            )
        provider_notes = (
            *research_snapshot.notes,
            *execution_snapshot.notes,
        )
        migrated_legacy_surfaces = (
            "research_snapshot.notes",
            "execution_snapshot.notes",
            "research_snapshot.fetch_log",
            "execution_snapshot.fetch_log",
            "execution_snapshot.fallback_reason",
            "snapshot_assembly_log",
        )

        return MetadataContext(
            contract_version="metadata.v1",
            serialization_shape="metadata_context.v1",
            runtime_owner="m0_data_adapter",
            observability_owner="engine_structured_logs",
            provider_diagnostics={
                "research_source_tag": research_snapshot.source_tag,
                "execution_source_tag": execution_snapshot.source_tag,
                "research_data_mode": research_snapshot.data_mode,
                "execution_data_mode": execution_snapshot.data_mode,
                "runtime_mode": runtime_mode,
                "research_as_of": research_snapshot.as_of,
                "execution_as_of": execution_snapshot.as_of,
                "signal_exec_basis": signal_exec_basis,
                "basis_deviation_flag": basis_deviation_flag,
                "basis_threshold": self.config.basis_alert_threshold,
                "research_stale": research_stale,
                "execution_stale": execution_stale,
                "research_latency_minutes": research_latency_minutes,
                "execution_latency_seconds": execution_latency_seconds,
                "valuation_context_status": (
                    None if valuation_context is None else valuation_context.availability_status
                ),
                "selected_contract": execution_snapshot.selected_contract,
                "selected_contract_expiry": execution_snapshot.selected_contract_expiry,
                "execution_contract_status": execution_snapshot.execution_contract_status,
                "quote_reference_type": execution_snapshot.quote_reference_type,
                "quote_quality_status": execution_snapshot.quote_quality_status,
                "quote_fallback_policy_scope": quote_fallback_policy["policy_scope"],
                "quote_fallback_policy_classification": quote_fallback_policy["classification"],
                "quote_fallback_canonical_execution_allowed": quote_fallback_policy[
                    "canonical_execution_reference_allowed"
                ],
                "quote_fallback_policy_action": quote_fallback_policy["policy_action"],
            },
            provider_warnings=tuple(dict.fromkeys(warnings)),
            provider_notes=tuple(provider_notes),
            fetch_logs={
                "research_fetch_log": research_fetch_log,
                "execution_fetch_log": execution_fetch_log,
            },
            snapshot_assembly_logs={
                "m0_data_adapter": snapshot_assembly_log,
            },
            fallback_annotations=tuple(fallback_annotations),
            source_debug_payloads={
                "valuation_context_bridge": to_serializable(valuation_context),
                "m0_contract": to_serializable(m0_contract),
                "quote_fallback_policy": quote_fallback_policy,
                "raw_provenance_detail": (
                    None if m0_contract is None else to_serializable(m0_contract.provenance)
                ),
                "research_fetch_log_keys": sorted((research_fetch_log or {}).keys()),
                "execution_fetch_log_keys": sorted((execution_fetch_log or {}).keys()),
            },
            migrated_legacy_surfaces=migrated_legacy_surfaces,
            bridge_posture=self._bridge_posture(),
        )

    @staticmethod
    def _bridge_posture() -> dict[str, dict[str, Any]]:
        # PR-6A freeze: event surfaces were removed from the live runtime chain.
        return {
            "valuation_context": {
                "classification": "sidecar",
                "direct_consumer_reads_allowed": False,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-7_remove_valuation_context",
            },
            "research_snapshot": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6A+PR-6B",
            },
            "execution_snapshot": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6B",
            },
            "m0_contract": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6A+PR-6B",
            },
            "basis_deviation_flag": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6B",
            },
            "research_stale": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6A+PR-6B",
            },
            "execution_stale": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6B",
            },
            "signal_exec_basis": {
                "classification": "compatibility_alias",
                "direct_consumer_reads_allowed": True,
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6B",
            },
            "snapshot_assembly_log": {
                "classification": "metadata_only",
                "direct_consumer_reads_allowed": True,
                "allowed_read_scope": "observability_only",
                "new_direct_reads_forbidden": True,
                "future_cutover_pr": "PR-6A+PR-6B",
            },
        }

    def _build_research_market_snapshot(
        self,
        research_snapshot: LSEGResearchSnapshot,
    ) -> ResearchMarketSnapshot:
        return ResearchMarketSnapshot(
            as_of=research_snapshot.as_of,
            eurusd_spot=research_snapshot.eurusd_spot,
            ecb_ois_3m_change_bp=research_snapshot.ecb_ois_3m_change_bp,
            fed_ois_3m_change_bp=research_snapshot.fed_ois_3m_change_bp,
            ecb_ois_1y_change_bp=research_snapshot.ecb_ois_1y_change_bp,
            fed_ois_1y_change_bp=research_snapshot.fed_ois_1y_change_bp,
            eu_2y_yield_bp=research_snapshot.eu_2y_yield_bp,
            us_2y_yield_bp=research_snapshot.us_2y_yield_bp,
            eu_10y_yield_bp=research_snapshot.eu_10y_yield_bp,
            us_10y_yield_bp=research_snapshot.us_10y_yield_bp,
            eurusd_realized_vol_pct=research_snapshot.eurusd_realized_vol_pct,
            eurusd_implied_vol_pct=research_snapshot.eurusd_implied_vol_pct,
            signal_object=research_snapshot.signal_object,
            source_tag=research_snapshot.source_tag,
            data_mode=research_snapshot.data_mode,
            fetch_log=research_snapshot.fetch_log,
        )

    def _build_valuation_context(
        self,
        research_snapshot: LSEGResearchSnapshot,
    ) -> ValuationContext:
        fetch_log = research_snapshot.fetch_log or {}
        manual_inputs = fetch_log.get("manual_inputs") or {}
        manual_fair_value = manual_inputs.get("fair_value_estimate")
        if research_snapshot.fair_value_estimate is None:
            return ValuationContext(
                fair_value_estimate=None,
                availability_status="missing",
                source_reference="missing",
                source_type="missing",
                provenance={
                    "research_source_tag": research_snapshot.source_tag,
                    "research_data_mode": research_snapshot.data_mode,
                    "manual_fair_value_detected": manual_fair_value is not None,
                },
            )
        if manual_fair_value is not None:
            return ValuationContext(
                fair_value_estimate=float(research_snapshot.fair_value_estimate),
                availability_status="provided",
                source_reference="research_snapshot.fetch_log.manual_inputs.fair_value_estimate",
                source_type="manual_input",
                compatibility_only=True,
                provenance={
                    "research_source_tag": research_snapshot.source_tag,
                    "research_data_mode": research_snapshot.data_mode,
                    "manual_fair_value_estimate": float(manual_fair_value),
                },
            )
        return ValuationContext(
            fair_value_estimate=float(research_snapshot.fair_value_estimate),
            availability_status="provided",
            source_reference="research_snapshot.fair_value_estimate",
            source_type="legacy_research_snapshot",
            compatibility_only=True,
            provenance={
                "research_source_tag": research_snapshot.source_tag,
                "research_data_mode": research_snapshot.data_mode,
                "manual_fair_value_detected": False,
            },
        )

    def _quote_fallback_policy(
        self,
        *,
        execution_snapshot: IBKRExecutionSnapshot,
        runtime_mode: str,
    ) -> dict[str, Any]:
        policy_scope = "live" if runtime_mode == "live" else "replay" if runtime_mode == "replay" else "observability"
        if not execution_snapshot.fallback_applied:
            return {
                "policy_scope": policy_scope,
                "classification": "not_applied",
                "canonical_execution_reference_allowed": True,
                "policy_action": "allow",
                "abort_at_m0": False,
                "policy_reason": "No quote fallback was applied.",
            }

        if policy_scope == "live":
            return {
                "policy_scope": policy_scope,
                "classification": "fatal_untrusted_live_fallback",
                "canonical_execution_reference_allowed": False,
                "policy_action": "abort",
                "abort_at_m0": True,
                "policy_reason": (
                    "Live quote fallback cannot be treated as a trusted canonical execution reference; abort at M0."
                ),
            }

        if (
            policy_scope == "replay"
            and execution_snapshot.quote_reference_type in _CANONICAL_REPLAY_FALLBACK_TYPES
            and execution_snapshot.execution_price_reference == "historical_bar_close"
        ):
            return {
                "policy_scope": policy_scope,
                "classification": "allowed_canonical_replay_reference",
                "canonical_execution_reference_allowed": True,
                "policy_action": "allow",
                "abort_at_m0": False,
                "policy_reason": (
                    "Replay historical bar close fallback is explicitly allowed as a canonical replay execution reference."
                ),
            }

        return {
            "policy_scope": policy_scope,
            "classification": "degraded_metadata_only",
            "canonical_execution_reference_allowed": False,
            "policy_action": "metadata_only",
            "abort_at_m0": False,
            "policy_reason": (
                "Quote fallback is retained for diagnostics/replay metadata only and is not a canonical execution reference."
            ),
        }

    def _quote_fallback_policy_payload(
        self,
        *,
        execution_snapshot: IBKRExecutionSnapshot,
        quote_fallback_policy: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "field_path": "execution_snapshot.quote_reference_type",
            "fallback_applied": execution_snapshot.fallback_applied,
            "fallback_reason": execution_snapshot.fallback_reason,
            "quote_reference_type": execution_snapshot.quote_reference_type,
            "quote_quality_status": execution_snapshot.quote_quality_status,
            "execution_price_reference": execution_snapshot.execution_price_reference,
            "fetch_mode": execution_snapshot.data_mode,
            "policy_scope": quote_fallback_policy["policy_scope"],
            "policy_classification": quote_fallback_policy["classification"],
            "canonical_execution_reference_allowed": quote_fallback_policy[
                "canonical_execution_reference_allowed"
            ],
            "policy_action": quote_fallback_policy["policy_action"],
        }

    def _quote_fallback_block_payload(
        self,
        *,
        execution_snapshot: IBKRExecutionSnapshot,
        quote_fallback_policy: dict[str, Any],
    ) -> dict[str, object] | None:
        if quote_fallback_policy["policy_action"] != "abort":
            return None
        return {
            "reason": quote_fallback_policy["policy_reason"],
            "payload": self._quote_fallback_policy_payload(
                execution_snapshot=execution_snapshot,
                quote_fallback_policy=quote_fallback_policy,
            ),
        }

    def _build_execution_market_snapshot(
        self,
        execution_snapshot: IBKRExecutionSnapshot,
    ) -> IBKRExecutionSnapshot:
        status, roll_rule = self._execution_contract_status(
            days_to_expiry=execution_snapshot.days_to_expiry,
        )
        selected_contract = execution_snapshot.selected_contract or execution_snapshot.front_contract
        selected_expiry = execution_snapshot.selected_contract_expiry or execution_snapshot.expiry
        return replace(
            execution_snapshot,
            selected_contract=selected_contract,
            selected_contract_expiry=selected_expiry,
            execution_contract_status=status,
            roll_rule_applied=roll_rule,
        )

    def _execution_contract_status(self, *, days_to_expiry: int | None) -> tuple[str, str]:
        if days_to_expiry is None:
            return "missing_days_to_expiry", "days_to_expiry_missing"
        if days_to_expiry <= 0:
            return "expired_or_same_day_expiry", "same_day_or_expired_contract_block"
        if days_to_expiry <= self.config.expiry_too_close_days:
            return "too_close_to_expiry", "too_close_window_detected"
        if days_to_expiry <= self.config.expiry_near_days:
            return "roll_required", "near_expiry_roll_monitor"
        return "eligible", "front_contract_selected"

    def _execution_contract_block_payload(
        self,
        execution_snapshot: IBKRExecutionSnapshot,
    ) -> dict[str, object] | None:
        if execution_snapshot.execution_contract_status not in {
            "missing_days_to_expiry",
            "expired_or_same_day_expiry",
        }:
            return None
        reason = (
            "Execution contract eligibility is unavailable because days_to_expiry is missing."
            if execution_snapshot.execution_contract_status == "missing_days_to_expiry"
            else "Execution contract is expired or same-day expiry and cannot pass the M0 boundary."
        )
        return {
            "reason": reason,
            "payload": {
                "selected_contract": execution_snapshot.selected_contract,
                "selected_contract_expiry": execution_snapshot.selected_contract_expiry,
                "days_to_expiry": execution_snapshot.days_to_expiry,
                "execution_contract_status": execution_snapshot.execution_contract_status,
                "roll_rule_applied": execution_snapshot.roll_rule_applied,
            },
        }

    @staticmethod
    def _freshness_status(*, research_stale: bool, execution_stale: bool) -> str:
        if research_stale and execution_stale:
            return "both_stale"
        if research_stale:
            return "research_stale"
        if execution_stale:
            return "execution_stale"
        return "fresh"
