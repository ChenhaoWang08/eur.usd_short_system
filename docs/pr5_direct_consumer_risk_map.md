# PR-5 Direct Consumer Risk Map

## Scope
覆盖对象：
- `RatesRelativeFairValueEngine`
- `M1`
- `M1.5`
- `M2`
- `M3`
- `M4`
- `M5`
- `M6`
- engine structured logs / observability

## Risk Map

### RatesRelativeFairValueEngine (Stage 2)
- Reads:
  - `research_market_snapshot` (canonical)
  - `research_stale` (compatibility alias)
  - `valuation_context` (sidecar bridge)
- Cutover breakage risk:
  - 若直接移除 `valuation_context`，fallback 输出可能从 `fallback` 退化为 `unavailable`，向下游扩散到 M3/M4/M5。
- Migration note:
  - 保持当前过渡读取，放入 PR-6B 首批处理。

### M1 Driver Pack
- Reads:
  - `research_snapshot` (compatibility alias)
  - `event_context` (sidecar)
  - `research_stale` (compatibility alias)
- Cutover breakage risk:
  - 事件窗口与 uncertainty flag 依赖 `event_context`；直接切断会改变 evidence 输出。
- Migration note:
  - PR-6A 第一批（事件消费者）。

### M1.5 Regime Layer
- Reads:
  - `research_snapshot` (compatibility alias)
  - `valuation_context` (sidecar)
  - `event_context` (sidecar)
  - `m0_contract` (compatibility alias, provenance only)
- Cutover breakage risk:
  - fair value 与 event bias 变更会直接改 regime confidence/state。
- Migration note:
  - PR-6A/6B 联动批次（依赖 M1 与 valuation path）。

### M2 Episode State Machine
- Reads:
  - `research_snapshot` (compatibility alias)
  - `valuation_context` (sidecar)
  - `event_context` (sidecar)
- Cutover breakage risk:
  - state inference / transition reason 使用 event + valuation bridge；切换不当会改变 episode state。
- Migration note:
  - PR-6A 主批，PR-6B 配套（valuation input）。

### M3 Mispricing & Watchlist
- Reads:
  - `research_snapshot` (compatibility alias)
  - `basis_deviation_flag` (compatibility alias)
  - `research_stale` (compatibility alias)
  - `m0_contract` (compatibility alias, provenance only)
- Cutover breakage risk:
  - tactical proxy note、setup downgrade 与 provenance 文案会变化。
- Migration note:
  - 放在 PR-6B（估值链路稳定后再迁）。

### M4 Research Risk Template
- Reads:
  - `research_snapshot` (compatibility alias)
  - `event_context` (sidecar)
  - `valuation_context` (sidecar)
  - `research_stale` (compatibility alias)
- Cutover breakage risk:
  - event invalidation 文本与 valuation reference 分支受影响。
- Migration note:
  - PR-6A（event 文本/语义）+ PR-6B（valuation reference）。

### M5 Final Gatekeeping
- Reads:
  - `execution_snapshot` (compatibility alias)
  - `basis_deviation_flag` (compatibility alias)
  - `execution_stale` (compatibility alias)
  - `event_context` (sidecar)
- Cutover breakage risk:
  - gate blockers/downgrades (`event_*`, `basis_deviation_flag`, `execution_stale`) 会直接改变 gate color。
- Migration note:
  - 事件部分归 PR-6A；execution/integrity alias 归 PR-6B。

### M6 Execution Risk Ticket
- Reads:
  - `execution_snapshot` (compatibility alias)
  - `signal_exec_basis` (compatibility alias)
- Cutover breakage risk:
  - entry/stop/target 映射与 ticket notes 依赖 basis alias；迁移错误会影响出票价格语义。
- Migration note:
  - PR-6B 后段（在 M5 稳定后）。

### Engine Structured Logs / Observability
- Reads:
  - `integrity_contract` (canonical)
  - `m0_contract` (compatibility alias fallback)
  - `metadata_context` (metadata canonical)
  - `event_context` (sidecar for override state)
  - `research_snapshot` / `execution_snapshot` (compatibility alias source trace fallback)
- Cutover breakage risk:
  - 若 metadata 未先落地，日志字段会丢失或继续依赖旧宽对象。
- Migration note:
  - 已在 PR-5 最小改造中先行切到 `metadata_context` 优先读取。

## Recommended Migration Order
1. PR-6A Event consumer cutover: `M1 -> M2 -> M4 -> M5(event proximity)`，并同步处理 engine override observability。
2. PR-6B Valuation consumer cutover: `RatesRelativeFairValueEngine fallback path -> M1.5 -> M2 -> M4 -> M3`。
3. PR-6B execution/integrity alias收口: `M5(execution/basis/stale) -> M6(signal_exec_basis/execution_snapshot)`。
4. 最后统一收口 compatibility aliases: `research_snapshot` / `execution_snapshot` / `m0_contract` / stale flags。
