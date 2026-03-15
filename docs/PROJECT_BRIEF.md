# PROJECT_BRIEF

## 一句话定义

Short EUR 系统是一个基于 LSEG 延迟研究层与 IBKR 实时执行层的、事件状态机驱动的 PFTM 工作流；它围绕 OIS 前端重定价、收益率曲线中长端确认、EUR/USD 错价窗口与最终 EUR futures 执行票据展开，默认自动运行，人工仅保留 Gate Approval 与 Ticket Approval 两个决策点。

## 目标

- 把事件驱动的 short EUR/USD thesis 转成可更新的 thesis 状态
- 生成可量化的 mispricing watchlist
- 生成可解释的 final gatekeeping
- 生成可执行但不自动下单的 risk ticket

## PFTM 骨架

- macro-fundamental idea generation
- gatekeeping
- risk management
- execution signal generation

## 范围

- 单一策略：Short EUR
- thesis 类型：事件驱动
- 研究对象：EUR/USD spot + OIS + EU/US rates curve
- 执行对象：EUR futures front contract

## 数据源分层

### LSEG Workspace API

- 研究层
- 信号层
- 复盘层

### IBKR 实时市场数据 + API

- 最终 gatekeeping
- 风控层
- 执行层信号

## 强制映射

- `signal_object = EUR/USD spot`
- `execution_object = EUR futures front contract`
- `signal_exec_basis`
- `basis_deviation_flag`

## 模块

- `M0 Data Adapter Layer`
- `M1 Event Driver Pack`
- `M2 Thesis State Machine`
- `M3 Mispricing & Watchlist Engine`
- `M4 Research Risk Template`
- `M5 Final Gatekeeping Engine`
- `M6 Execution Risk Ticket`

## 审批点

### Gate Approval

- `approve`
- `downgrade`
- `reject`

### Ticket Approval

- `approve`
- `reject`

## 非目标

- 多币种、多策略平台
- 自动下单 / 自动执行 / 自动路由
- 全市场 ranking
- 完整 portfolio optimizer
- 以技术指标为主的交易系统
- 高频 / 日内微观结构交易
- 使用 TradingView 作为系统数据源
