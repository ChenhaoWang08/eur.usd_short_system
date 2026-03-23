# PR-6B Valuation Consumer Inventory Readout

## 范围与结论
本次盘点聚焦 `valuation_context` 的 direct consumer 与主链影响面。结论：

- `M1.5 / M2 / M4` 原有 direct read 已全部切断。
- `RatesRelativeFairValueEngine` 仍保留 `valuation_context` 读取，但仅用于 Stage 2 内部 compatibility fallback（非 canonical decision input）。
- `engine structured logs` 的估值兼容面文案已更新为 sidecar-only 口径。

## 盘点结果（Cutover 前 -> Cutover 后）

| 模块 | Cutover 前 direct read | 当前状态 | 当前 canonical source | 风险备注 |
| --- | --- | --- | --- | --- |
| `rates_relative_fair_value.py` | `context.valuation_context.fair_value_estimate` fallback | 保留（兼容） | Stage 2 模型输出；sidecar 仅 fallback | 仍有兼容债务，后续 PR-7 可彻底移除 |
| `m1_5_regime_layer.py` | `context.valuation_context.fair_value_estimate` | 已移除 | `valuation_output.fair_value_estimate`（仅 `availability_status=derived`） | direct sidecar 输入已切断 |
| `m2_thesis_state_machine.py` | `context.valuation_context.fair_value_estimate` | 已移除 | 同上 | direct sidecar 输入已切断 |
| `m4_research_risk_template.py` | `_valuation_reference` 中 fallback 到 `context.valuation_context` | 已移除 | `valuation_output`（derived）+ 非 fallback tactical proxy | manual/legacy sidecar 不再进入 M4 canonical target 路径 |
| `engine.py` structured log | `("valuation_context", "research_snapshot.fair_value_estimate")` | 已更新 | `("valuation_context_sidecar",)` | 减少误导性“主链输入”暗示 |

## 字段映射（旧读法 -> 新读法）

- `valuation_context.fair_value_estimate` -> `valuation_output.fair_value_estimate`（仅 derived）
- `valuation_context` 主链 price gap 计算 -> `valuation_output` 主链输入；非 derived 时回退到 spot-neutral（M1.5/M2）
- `M4` valuation reference 中 `valuation_context` fallback -> 删除；非 derived 时走非 sidecar fallback（spot-sigma）

## 继续保留 direct read 的风险
唯一残余 direct read 在 `RatesRelativeFairValueEngine` fallback：

- 风险：manual/legacy value 仍可能进入 Stage 2 fallback artifact。
- 当前缓释：M1.5/M2/M4 只在 derived 条件下把 valuation 当 canonical 输入，阻断 sidecar 影响主链判断。
- 后续建议：PR-7 中完成 `valuation_context` sidecar 移除并替换 fallback 策略。
