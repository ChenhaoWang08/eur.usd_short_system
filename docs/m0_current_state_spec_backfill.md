# M0 Current-State Spec Backfill

## 1. Objective

这份文档的目标是回填 **当前代码库里真实存在的 M0 行为**，供 owner 审阅。

本文档只回答：

- M0 现在到底负责什么
- M0 现在实际输出什么
- M0 现在的 canonical boundary 和 compatibility surface 是什么
- M0 现在如何处理 ingestion / metadata / fallback / integrity / admission / errors
- M0 现在如何与 M1-M6 和 engine 交互

本文档不做：

- 新逻辑设计
- 代码整改
- 未来态 spec 替代

改进候选仅放在文末 `Improvement Options`，且只作为候选方案。

## 2. Current Responsibilities

当前 M0 的 runtime owner 是：

- `DataAdapterLayer`

当前 M0 的真实职责是：

1. 接收两类上游输入：
   - `LSEGResearchSnapshot`
   - `IBKRExecutionSnapshot`
2. 将 raw research input 收缩为 `ResearchMarketSnapshot`
3. 将 raw execution input 规范化为带 contract / quote quality 状态的 `execution_market_snapshot`
4. 组装 sidecar：
   - `event_context`
   - `valuation_context`
5. 派生 integrity summary：
   - freshness
   - provenance
   - basis
   - admission / blocker
6. 在进入 M1 之前执行 M0 boundary 级别的 fail-closed 检查
7. 输出 `CanonicalMarketContext`

当前 M0 **不是**：

- fair value engine
- event policy engine
- regime / episode owner
- gate / workflow owner

## 3. Current Inputs

### 3.1 Research data ingestion

当前 research data 进入 M0 有两条路径：

1. `live` 路径
   - `short_eur_system/__main__.py::_load_live_payload()`
   - 调用 `LsegWorkspaceAdapter.fetch_research_snapshot()`
2. `replay` 路径
   - `short_eur_system/__main__.py::_load_payload()`
   - 从 payload 文件构造 `LSEGResearchSnapshot`

当前 raw research input 类型是：

- `LSEGResearchSnapshot`

当前 raw research input 仍是宽对象，包含：

- market facts
- fair value scalar
- event metadata
- fetch metadata

当前关键字段：

- `as_of`
- `eurusd_spot`
- `fair_value_estimate`
- `ecb_ois_3m_change_bp`
- `fed_ois_3m_change_bp`
- `ecb_ois_1y_change_bp`
- `fed_ois_1y_change_bp`
- `eu_2y_yield_bp`
- `us_2y_yield_bp`
- `eu_10y_yield_bp`
- `us_10y_yield_bp`
- `eurusd_realized_vol_pct`
- `eurusd_implied_vol_pct`
- `event_name`
- `hours_to_event`
- `event_bias`
- `notes`
- `signal_object`
- `source_tag`
- `data_mode`
- `fetch_log`
- `event_override`
- `override_log`

### 3.2 Execution data ingestion

当前 execution data 进入 M0 也有两条路径：

1. `live` 路径
   - `short_eur_system/__main__.py::_load_live_payload()`
   - 调用 `IBKRTwsAdapter.fetch_execution_snapshot()`
2. `replay` 路径
   - `short_eur_system/__main__.py::_load_payload()`
   - 从 payload 文件构造 `IBKRExecutionSnapshot`

当前 raw execution input 类型是：

- `IBKRExecutionSnapshot`

当前关键字段：

- `as_of`
- `front_contract`
- `expiry`
- `days_to_expiry`
- `bid`
- `ask`
- `last`
- `bar_open`
- `bar_high`
- `bar_low`
- `bar_close`
- `session_vwap`
- `candidate_contracts`
- `contract_selection_mode`
- `selected_contract`
- `selected_contract_expiry`
- `execution_contract_status`
- `roll_rule_applied`
- `live_quote_available`
- `bid_ask_snapshot_available`
- `quote_reference_type`
- `quote_quality_status`
- `fallback_applied`
- `fallback_reason`
- `execution_price_reference`
- `notes`
- `execution_object`
- `source_tag`
- `data_mode`
- `fetch_log`

## 4. Current Outputs

当前 M0 输出对象是：

- `CanonicalMarketContext`

它当前分为三层。

### 4.1 Canonical M0 core

当前 canonical core 是：

1. `research_market_snapshot`
2. `execution_market_snapshot`
3. `integrity_contract`

### 4.2 Attached sidecars

当前 M0 仍然显式挂出：

- `event_context`
- `valuation_context`

### 4.3 Retained wide / compatibility fields

当前 `CanonicalMarketContext` 仍保留：

- `signal_object`
- `execution_object`
- `signal_exec_basis`
- `basis_deviation_flag`
- `basis_threshold`
- `research_stale`
- `execution_stale`
- `research_latency_minutes`
- `execution_latency_seconds`
- `runtime_mode`
- `research_snapshot`
- `execution_snapshot`
- `m0_contract`
- `snapshot_assembly_log`

### 4.4 Field classification

#### Facts

- `research_market_snapshot.*`
- `execution_market_snapshot.*`
- `signal_object`
- `execution_object`

#### Metadata

- `event_context.*`
- `valuation_context.*`
- `fetch_log`
- `notes`
- `snapshot_assembly_log`
- `source_tag`
- `data_mode`

#### Integrity / admission

- `integrity_contract.*`
- `m0_contract.*`
- `research_stale`
- `execution_stale`
- `research_latency_minutes`
- `execution_latency_seconds`
- `runtime_mode`
- `signal_exec_basis`
- `basis_deviation_flag`
- `basis_threshold`

#### Error / diagnostics

- `WorkflowRuntimeError`
- `integrity_contract.blocker_code`
- `integrity_contract.blocker_reason`
- `integrity_contract.blocker_payload`
- `snapshot_assembly_log`
- `fetch_log.missing_fields`

## 5. Canonical Boundary

当前 M0 的 canonical boundary 已经明确为：

### 5.1 `research_market_snapshot`

只包含 research market observables：

- `as_of`
- `eurusd_spot`
- `ecb_ois_3m_change_bp`
- `fed_ois_3m_change_bp`
- `ecb_ois_1y_change_bp`
- `fed_ois_1y_change_bp`
- `eu_2y_yield_bp`
- `us_2y_yield_bp`
- `eu_10y_yield_bp`
- `us_10y_yield_bp`
- `eurusd_realized_vol_pct`
- `eurusd_implied_vol_pct`
- `signal_object`
- `source_tag`
- `data_mode`
- `fetch_log`

这里已经 **不再** 包含：

- `fair_value_estimate`
- `event_name`
- `hours_to_event`
- `event_bias`
- `event_override`
- `override_log`

### 5.2 `execution_market_snapshot`

当前 canonical execution snapshot 仍沿用 `IBKRExecutionSnapshot`，但其 contract/quote quality 字段已成为 canonical execution-side facts：

- `candidate_contracts`
- `contract_selection_mode`
- `selected_contract`
- `selected_contract_expiry`
- `execution_contract_status`
- `roll_rule_applied`
- `live_quote_available`
- `bid_ask_snapshot_available`
- `quote_reference_type`
- `quote_quality_status`
- `fallback_applied`
- `fallback_reason`
- `execution_price_reference`

### 5.3 `integrity_contract`

当前 `integrity_contract` 类型是：

- `M0ContractSurface`

字段为：

- `contract_version`
- `admission_status`
- `admission_eligible`
- `blocker_status`
- `blocker_code`
- `blocker_reason`
- `blocker_payload`
- `freshness_status`
- `freshness_evidence`
- `provenance`

当前版本：

- `contract_version = "m0.v1"`

## 6. Compatibility Surfaces

当前 M0 的 compatibility surfaces 是：

### 6.1 Alias surfaces

- `research_snapshot` -> 当前等同于 `research_market_snapshot`
- `execution_snapshot` -> 当前等同于 `execution_market_snapshot`
- `m0_contract` -> 当前等同于 `integrity_contract`

注意：

- 这些 alias 不再指向 raw provider DTO
- 但命名仍沿用旧 surface，容易被误读

### 6.2 Sidecar bridges

- `event_context`
- `valuation_context`

它们不是 core market boundary，但当前仍由 M0 一起输出，供下游兼容消费。

### 6.3 Wide summary fields

这些字段也仍被下游直接消费：

- `signal_exec_basis`
- `basis_deviation_flag`
- `research_stale`
- `execution_stale`
- `research_latency_minutes`
- `execution_latency_seconds`
- `runtime_mode`
- `snapshot_assembly_log`

结论：

- canonical core 已建立
- 但 `CanonicalMarketContext` 仍然是一个带 compatibility baggage 的 wide runtime object

## 7. Runtime Assembly Path

当前运行路径如下：

1. `__main__.py` 通过 replay loader 或 live adapters 获取：
   - `LSEGResearchSnapshot`
   - `IBKRExecutionSnapshot`
2. `ShortEurWorkflowEngine.run()` 首先调用：
   - `DataAdapterLayer.run(research_snapshot, execution_snapshot, now=...)`
3. `DataAdapterLayer.run()` 内部执行：
   - `_build_research_market_snapshot()`
   - `_build_event_context()`
   - `_build_valuation_context()`
   - `_build_execution_market_snapshot()`
   - freshness / basis / runtime_mode 计算
   - M0 blocker 检查
   - `_build_m0_contract()`
   - `snapshot_assembly_log` 组装
4. 成功后返回 `CanonicalMarketContext`
5. engine 才继续进入：
   - valuation
   - M1
   - M1.5
   - M2
   - M3
   - M4
   - M5
   - M6

### 7.1 Research assembly path

`_build_research_market_snapshot()` 会把 raw `LSEGResearchSnapshot` 收缩成 stripped `ResearchMarketSnapshot`。

### 7.2 Execution assembly path

`_build_execution_market_snapshot()` 会：

- 若 `selected_contract` 为空，则回填为 `front_contract`
- 若 `selected_contract_expiry` 为空，则回填为 `expiry`
- 按 `days_to_expiry` 重新计算：
  - `execution_contract_status`
  - `roll_rule_applied`

### 7.3 Event sidecar assembly path

`_build_event_context()` 当前规则：

- 有 `event_override` -> `availability_status = "provided"`，`source_reference = "event_override"`
- 若 fetch log 证明默认 event 三字段原本缺失 -> `availability_status = "missing"`，`source_reference = "no_event_bridge_at_m0"`
- 否则 -> `availability_status = "provided"`，`source_reference = "research_snapshot.event_fields"`

### 7.4 Valuation sidecar assembly path

`_build_valuation_context()` 当前规则：

- 没有 `fair_value_estimate` -> `availability_status = "missing"`
- 有 manual input -> `source_type = "manual_input"`，`compatibility_only = true`
- 否则 -> `source_type = "legacy_research_snapshot"`，`compatibility_only = true`

## 8. Integrity / Admission Behavior

### 8.1 Freshness

阈值来自 `WorkflowConfig`：

- `research_stale_after_minutes = 180`
- `execution_stale_after_seconds = 30`

规则：

- `research_latency_minutes >= 180` -> `research_stale = true`
- `execution_latency_seconds >= 30` -> `execution_stale = true`

`integrity_contract.freshness_status` 当前只分为：

- `fresh`
- `research_stale`
- `execution_stale`
- `both_stale`

### 8.2 Basis

当前 basis 定义为：

- `signal_exec_basis = execution_market_snapshot.mid_price - research_market_snapshot.eurusd_spot`

阈值：

- `basis_alert_threshold = 0.0015`

规则：

- `abs(signal_exec_basis) >= 0.0015` -> `basis_deviation_flag = true`

### 8.3 Contract eligibility

当前 M0 按 `days_to_expiry` 结构化输出：

- `missing_days_to_expiry`
- `expired_or_same_day_expiry`
- `too_close_to_expiry`
- `roll_required`
- `eligible`

规则：

- `days_to_expiry is None` -> `missing_days_to_expiry`
- `days_to_expiry <= 0` -> `expired_or_same_day_expiry`
- `days_to_expiry <= 3` -> `too_close_to_expiry`
- `days_to_expiry <= 10` -> `roll_required`
- 其他 -> `eligible`

### 8.4 Current admission / blocker rules

当前 M0 在进入 M1 前会直接阻断两类情况。

#### A. Execution contract blocking

当 `execution_contract_status` 属于：

- `missing_days_to_expiry`
- `expired_or_same_day_expiry`

时，M0 直接抛出：

- `WorkflowRuntimeError`
- `error_code = "M0_EXECUTION_CONTRACT_STATUS_BLOCKING"`

并附带：

- `selected_contract`
- `selected_contract_expiry`
- `days_to_expiry`
- `execution_contract_status`
- `roll_rule_applied`
- serialized `m0_contract`

#### B. Missing live IV blocking

当：

- `research_snapshot.data_mode == "live"`
- 且 `eurusd_implied_vol_pct is None`

时，M0 直接抛出：

- `WorkflowRuntimeError`
- `error_code = "M0_REQUIRED_SIGNAL_FIELD_MISSING"`
- `error_message = "Live research snapshot is missing required EUR/USD implied vol."`

### 8.5 What does not block at M0 today

以下情况当前不会在 M0 直接阻断：

- `too_close_to_expiry`
- `roll_required`
- quote fallback
- event context missing
- manual / legacy valuation sidecar
- basis deviation
- stale research / stale execution

它们会被暴露，但不会直接终止 M0。

## 9. Metadata Handling

### 9.1 Current metadata leakage status

当前 metadata quarantine 是 **部分完成，不是完全完成**。

已完成的部分：

- event 已从 `research_market_snapshot` 移出
- fair value 已从 `research_market_snapshot` 移出
- quote fallback 已结构化

未完成的部分：

- `event_context` 仍随 M0 context 一起输出
- `valuation_context` 仍随 M0 context 一起输出
- raw `LSEGResearchSnapshot` 仍会在 provider 层注入 event defaults / fair value scalar
- 下游仍会直接消费 sidecar 与 compatibility alias

### 9.2 Metadata still consumed downstream

当前 metadata 仍通过以下 surface 向下游泄漏：

- `event_context`
- `valuation_context`
- `fetch_log`
- `notes`
- `snapshot_assembly_log`

### 9.3 Current quarantine quality

当前结论是：

- `research_market_snapshot` 已经基本做到 metadata quarantine
- `CanonicalMarketContext` 整体还没有做到 metadata quarantine

## 10. Error Handling

### 10.1 Current M0 error model

当前 M0 使用：

- `WorkflowRuntimeError`

关键字段包括：

- `module_name`
- `source_tag`
- `error_code`
- `error_message`
- `blocking`
- `degraded_mode`
- `payload`

### 10.2 Fatal / degraded / info taxonomy

当前 M0 **没有** 一个独立、完整的 `fatal / degraded / info` contract enum。

现状是：

- fatal / blocking：
  - 通过 `WorkflowRuntimeError(blocking=True, degraded_mode=False)` 表达
- degraded / info：
  - 主要通过字段和 provenance 暴露
  - 没有单独的 M0 error contract object

因此当前分类是：

- `blocking` 已有
- `degraded` / `info` 主要是隐式字段化，不是完整错误分类体系

### 10.3 Engine abort at M0

当前 engine 已支持 `abort at M0`。

实现路径：

1. `ShortEurWorkflowEngine.run()` 首先调用 `self.data_adapter.run(...)`
2. 若 `DataAdapterLayer.run()` 抛出 `WorkflowRuntimeError`
3. engine 不会捕获该异常，也不会继续 record / downstream stages
4. `__main__.py::main()` 顶层捕获 `WorkflowRuntimeError`
5. 输出 `runtime_error` structured log，并 `SystemExit(1)`

结论：

- 当前 M0 已经是实际的 fail-closed boundary
- 且 abort 发生在 M1 之前

## 11. Fallback Handling

### 11.1 Quote fallback

当前 quote fallback 发生在 `IBKRTwsAdapter.fetch_execution_snapshot()`。

规则：

- `bid/ask/last` 全缺 -> 用 `latest_bar.close` 补齐三者
- `bid` 缺 -> 用 `last` 或 `ask` 补
- `ask` 缺 -> 用 `last` 或 `bid` 补
- 只有 `last` -> 把 `bid/ask` 设成 `last`
- `last` 缺但 `bid/ask` 在 -> `last = mid`

当前 quote fallback **会影响 canonical outputs**，因为：

- 回填后的价格直接进入 `execution_market_snapshot.bid/ask/last`
- basis / M5 / M6 仍会继续消费这些价格

但它已经不再是黑盒，因为会同时输出：

- `live_quote_available`
- `bid_ask_snapshot_available`
- `quote_reference_type`
- `quote_quality_status`
- `fallback_applied`
- `fallback_reason`
- `execution_price_reference`

### 11.2 Valuation fallback

当前 M0 本身不做 fair value 计算，但会接收并桥接 valuation sidecar。

当前 valuation sidecar 的两种 fallback-like 来源：

- `manual_input`
- `legacy_research_snapshot`

它们不会改变 `research_market_snapshot`，但会影响：

- `valuation_context`
- downstream consumers that still read `valuation_context`

### 11.3 Raw provider fallback / enrichment

当前 raw provider 层仍有两类明显的 enrichment：

#### LSEG live adapter

- `fair_value_estimate` 直接来自 `manual_fair_value_estimate`
- 无 event bridge 时写入：
  - `event_name = "Live market snapshot"`
  - `hours_to_event = 999.0`
  - `event_bias = 0.0`

M0 对这两类 enrichment 的处理是：

- fair value -> 迁出到 `valuation_context`
- missing event defaults -> 转换为 `event_context.availability_status = "missing"`

#### IBKR live adapter

- quote 不完整时合成可运行 snapshot
- contract 选择默认按 expiry 升序选择

### 11.4 Replay vs live

当前 replay 不是 “live 失败后的自动 fallback”。

当前实现是：

- `live` 与 `replay` 是两条显式 runtime mode
- `replay` 通过 `_load_payload()` 进入
- 不是 M0 内部自动降级到 sample payload

## 12. Downstream Consumers

### 12.1 M1

M1 当前从 M0 读取：

- `research_snapshot` / `research_market_snapshot` 的 rates / vol facts
- `event_context`
- `research_stale`

用途：

- driver evidence
- `event_window_active`
- uncertainty flags

### 12.2 M1.5

M1.5 当前从 M0 读取：

- `research_snapshot`
- `valuation_context`
- `event_context`
- `m0_contract`

用途：

- fair value vs spot gap
- event bias
- provenance trace

### 12.3 M2

M2 当前从 M0 读取：

- `research_snapshot`
- `valuation_context`
- `event_context`

用途：

- price gap
- event bias
- next catalyst

### 12.4 M3

当前 M3 仍直接读取部分 M0 wide summary：

- `basis_deviation_flag`
- `research_stale`
- `m0_contract` version visibility

M3 不再从 M0 读取 fair value 主路径，但仍会带出与 M0 freshness / basis 相关的 qualification downgrade。

### 12.5 M4

M4 当前从 M0 读取：

- `event_context`
- `valuation_context`
- `research_stale`

用途：

- risk template completeness
- invalidation / target generation的部分输入

### 12.6 M5

M5 当前从 M0 读取：

- `execution_stale`
- `basis_deviation_flag`
- `event_context`
- `execution_market_snapshot`

用途：

- blocker / downgrade
- event proximity
- execution readiness

### 12.7 M6

M6 当前从 M0 读取：

- `execution_snapshot` / `execution_market_snapshot`
- `signal_exec_basis`

用途：

- entry/stop/target execution mapping
- ticket payload generation

### 12.8 Direct-consumer migration status

当前并不是所有 direct consumers 都完全切到了 sidecar/context 新路径。

现状是：

- event consumers 已基本切到 `event_context`
- valuation consumers 已部分切到 `valuation_context`
- 但很多模块仍读取：
  - `research_snapshot`
  - `execution_snapshot`
  - `basis_deviation_flag`
  - `research_stale`
  - `execution_stale`
  - `m0_contract`

结论：

- direct consumers 已部分迁移
- 但 wide compatibility surface 仍在运行主链中被实际消费

## 13. Engine Interaction

当前 M0 与 engine 的真实接口关系如下：

1. engine 的第一阶段就是 M0
2. `record("M0 Data Adapter Layer", ...)` 只会在 M0 成功返回后执行
3. 成功时：
   - `stage_snapshots["M0 Data Adapter Layer"]` 会记录整个 `CanonicalMarketContext`
   - `structured_logs` 会记录 `m0_context_boundary_log`
4. 失败时：
   - engine 之后的 valuation / M1-M6 根本不会运行
   - CLI 会输出 `runtime_error`

当前 structured observability 中，M0 主要以这些字段暴露：

- `canonical_surface = "m0_contract"`
- `canonical_contract_version = "m0.v1"`
- `availability_status = admission_status`
- `freshness_status`
- `legality_state = blocker_status`
- `reason_codes = blocker_code`

## 14. Known Issues

### 14.1 M0 still emits a wide runtime object

canonical core 已存在，但 `CanonicalMarketContext` 仍同时输出：

- sidecars
- alias
- summary booleans
- assembly log

### 14.2 Metadata quarantine is only partial

- event / fair value 已从 `research_market_snapshot` 迁出
- 但没有从 M0 整体 context 面完全隔离

### 14.3 Raw provider schemas are still wide

当前 raw provider DTO 仍然保留：

- `LSEGResearchSnapshot.fair_value_estimate`
- `LSEGResearchSnapshot.event_*`

因此 M0 的 clean boundary 依赖 adapter 层再收缩，而不是 provider DTO 本身天然干净。

### 14.4 Current readout/doc set has lineage drift

repo 中部分早期 readout 记录的是 pre-fix 行为，例如：

- `docs/quote_fallback_readout.md`
- `docs/event_default_lineage_readout.md`

这些文档对 lineage 有帮助，但已经不是当前 M0 行为的直接 source of truth。

## 15. Residual Risks

### 15.1 Spec risk

- `integrity_contract` 已 formalized，但还不是唯一 truth surface
- owner 审阅时仍容易被 alias surface 误导

### 15.2 Code risk

- quote fallback 仍能进入 canonical execution prices
- `too_close_to_expiry` / `roll_required` 当前可见但不阻断
- manual / legacy valuation sidecar 仍可能影响下游判断

### 15.3 Compatibility debt

- `research_snapshot`
- `execution_snapshot`
- `m0_contract`
- `event_context`
- `valuation_context`
- raw provider wide DTO

这些都表明：M0 已经收紧，但兼容债务仍然存在。

### 15.4 Top 3 priorities if M0 is further changed

1. 完整 metadata quarantine
2. 更严格的 fail-closed admission policy
3. 完整 structured error contract

## 16. Improvement Options

以下只是候选方案，不是本次 backfill 的执行建议。

### Option A: Metadata Quarantine Strengthening

- 目标：
  - 让 event / valuation sidecars 不再默认附着在 M0 runtime context 上
- 影响范围：
  - `m0_data_adapter.py`
  - direct consumers of `event_context` / `valuation_context`
  - docs / replay fixtures / tests
- 风险：
  - 会打破当前 sidecar-based compatibility
- 是否建议优先做：
  - `Yes`

### Option B: Fail-Closed Admission Tightening

- 目标：
  - 让更多 execution readiness / fallback 条件在 M0 直接分级处理
- 影响范围：
  - M0 blocker rules
  - engine early abort
  - replay / acceptance expectations
- 风险：
  - 会直接改变系统可推进率
- 是否建议优先做：
  - `Yes`

### Option C: Full Structured Error Contract

- 目标：
  - 把 fatal / degraded / info 正式收口成统一 contract，而不是混在 error + provenance + fields 里
- 影响范围：
  - `domain.py`
  - `m0_data_adapter.py`
  - `engine.py`
  - logging / replay / tests
- 风险：
  - 涉及跨层面 contract 演进
- 是否建议优先做：
  - `Medium`

### Option D: Raw Provider Schema Cleanup

- 目标：
  - 让 raw provider DTO 自身就不再带 event / manual fair value 这类宽字段
- 影响范围：
  - `lseg_workspace.py`
  - replay loader
  - live loader
  - fixtures / docs
- 风险：
  - 触碰最上游输入层，回归面更广
- 是否建议优先做：
  - `Medium`

## Appendix A. Code Paths

当前与 M0 直接相关的关键代码路径：

- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/domain.py`
- `short_eur_system/__main__.py`
- `short_eur_system/adapters/lseg_workspace.py`
- `short_eur_system/adapters/ibkr_tws.py`
- `short_eur_system/engine.py`

当前 M0 被下游直接使用的主要路径：

- `short_eur_system/m1_event_driver.py`
- `short_eur_system/m1_5_regime_layer.py`
- `short_eur_system/m2_thesis_state_machine.py`
- `short_eur_system/m3_mispricing_watchlist.py`
- `short_eur_system/m4_research_risk_template.py`
- `short_eur_system/m5_final_gatekeeping.py`
- `short_eur_system/m6_execution_risk_ticket.py`
- `short_eur_system/rates_relative_fair_value.py`

## Appendix B. Runtime Evidence

当前可直接证明 M0 行为的 artifacts：

### 1. Baseline / lineage

- `artifacts/stage1/final1_5_live_baseline_last_success.json`
  - 作用：证明 Stage 1 之前的 live lineage 和原始问题版本

### 2. Current positive M0 after-state

- `artifacts/stage1/post_stage1_replay_output.json`
  - 证明：
    - `research_market_snapshot` 不再带 event / fair value
    - `execution_market_snapshot` 已带 contract / quote quality 字段
    - `event_context` / `valuation_context` 已 sidecar 化
    - `m0_contract = m0.v1`

### 3. Current fail-closed expiry evidence

- `artifacts/stage1/post_stage1_same_day_expiry_error.json`
  - 证明：
    - `days_to_expiry = 0` -> `expired_or_same_day_expiry`
    - `M0_EXECUTION_CONTRACT_STATUS_BLOCKING`
    - 系统在 M1 前终止

### 4. Current quote fallback transparency evidence

- `artifacts/stage1/post_stage1_quote_fallback_context.json`
  - 证明：
    - `quote_reference_type = historical_bar_close`
    - `quote_quality_status = fallback_bar_close`
    - `fallback_applied = true`

### 5. Current event quarantine evidence

- `artifacts/stage1/post_stage1_event_context_missing.json`
  - 证明：
    - `event_context.availability_status = missing`
    - `source_reference = no_event_bridge_at_m0`
    - M0 未再把 default event 直接保留在 market snapshot 中

## Appendix C. Relevant Tests

与当前 M0 最直接相关的测试：

### 1. `tests/unit/test_m0_contract.py`

覆盖：

- `m0_contract` shape
- freshness serialization
- blocker serialization
- compatibility aliases
- event / valuation sidecar quarantine
- same-day expiry blocking
- quote fallback structured visibility
- replay-visible M0 contract

### 2. `tests/replay/test_acceptance_replays.py`

覆盖：

- replay path 中 `m0.v1` contract 可见
- M0 stage snapshot 在正例和负例链路里都能被验证

### 3. `tests/unit/test_v1_5_observability.py`

覆盖：

- `m0_context_boundary_log`
- M0 在 structured logs 里的 canonical contract version
- override bridge observability

### 4. `tests/integration/test_workflow.py`

覆盖：

- M0 作为 workflow 第一阶段时的整体链路稳定性

## Appendix D. Open Questions

以下问题在当前工作区中仍未完全证据化，或需要 owner 明确口径：

1. `too_close_to_expiry` 和 `roll_required` 是否应继续留在 M0 non-blocking 区间
2. `event_context` 与 `valuation_context` 是否仍应视为 “M0 boundary 内的 sidecar”，还是应迁为独立上游 artifact
3. `research_snapshot` / `execution_snapshot` 这些 alias 何时可以不再作为主运行期消费面
4. 当前 raw provider DTO 是否需要继续保留 `fair_value_estimate` 和 `event_*`
5. `docs/quote_fallback_readout.md` 与 `docs/event_default_lineage_readout.md` 这类 lineage 文档，是否需要在文档层显式标注为 historical-only
