# Stage 3 M4 Risk Template Spec

## Goal

把 M4 从 research draft narrative 收口为结构化 risk template。

## Canonical Surface

- `research_risk_template.risk_template_contract`

## Required Fields

- `entry_reference_zone`
- `invalidation_rule`
- `target_reference`
- `expected_reversion_path`
- `validity_window`
- `risk_reward_estimate`
- `template_quality_state`
- `template_missing_fields`

## Quality State

- `complete`
- `partial`
- `missing_dependency`
- `blocked`

## Missing Dependency Rule

zone 缺失时，必须区分：

- `valuation_output_missing`
- `setup_not_ready`
- `execution_reference_zone_missing`
