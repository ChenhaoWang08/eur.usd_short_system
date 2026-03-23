# PR-6B Legacy Valuation Sidecar Cleanup Readout

## manual_input / legacy_research_snapshot 流入路径识别

当前 sidecar 来源仍在 M0：

- `manual_input`:
  - `research_snapshot.fetch_log.manual_inputs.fair_value_estimate`
  - 映射为 `valuation_context.source_type = "manual_input"`
- `legacy_research_snapshot`:
  - `research_snapshot.fair_value_estimate`
  - 映射为 `valuation_context.source_type = "legacy_research_snapshot"`

## 阻断策略（本 PR 落地）

### M1.5
- 不再读取 `valuation_context`
- 仅在 `valuation_output.availability_status=derived` 时采用 `fair_value_estimate`
- 因此 manual/legacy sidecar 无法再直接影响 M1.5 主链判断

### M2
- 不再读取 `valuation_context`
- 仅 derived valuation 可进入 `price_gap` 主链
- 非 derived 时退回 spot-neutral

### M4
- 删除 `valuation_context` fallback
- tactical proxy 仅允许 `fallback_triggered=false` 的 canonical proxy
- fallback proxy / sidecar 情况下退回非 sidecar 的 spot-sigma 路径

## compatibility 保留但不进主链

仍保留的 compatibility surface：
- `valuation_context`（M0 sidecar）
- Stage 2 fallback artifact 中的 legacy 来源标记

但其用途被限制为：
- observability
- replay/audit
- backward-compatible artifact 留痕

禁止用途：
- M1.5 / M2 / M4 canonical decision logic

## residual debt

- `rates_relative_fair_value.py` 仍可使用 sidecar 生成 fallback `valuation_output`
- 后续 PR-7 建议：去 sidecar 化 fallback，并改为完全 canonical-only 的 unavailable/alternate policy
