# PR-6B Valuation Posture Freeze Readout

## Owner 口径落地
`valuation_context` 在本 PR 明确冻结为：

- sidecar / compatibility bridge
- 非 canonical core
- 非 canonical decision input
- 禁止新增 direct reads

## 代码冻结点

1. `short_eur_system/m0_data_adapter.py`
- `bridge_posture["valuation_context"]["direct_consumer_reads_allowed"] = False`
- `new_direct_reads_forbidden = True`
- `future_cutover_pr = "PR-7_remove_valuation_context"`

2. `short_eur_system/domain.py`
- `ValuationContext` 增加 compatibility-only 注释
- `CanonicalMarketContext.valuation_context` 标注为 replay/audit sidecar

3. `short_eur_system/engine.py`
- Stage 2 structured log 兼容面改为 `valuation_context_sidecar`
- fallback 状态文案改为 `compatibility_sidecar_fallback`

## compatibility-only 保留项

- `valuation_context.fair_value_estimate`
- `valuation_context.source_reference`
- `valuation_context.source_type`
- `valuation_context.provenance`

以上字段仅允许用于：
- fallback artifact 保留
- observability
- replay / audit

不允许用于：
- M1.5 / M2 / M4 canonical decision path

## residual compatibility debt

- Stage 2 fallback 仍可读取 `valuation_context`（内部兼容路径）
- 该债务已显式标记为 PR-7 清理项
