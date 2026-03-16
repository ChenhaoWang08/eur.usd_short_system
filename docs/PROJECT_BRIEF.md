# PROJECT_BRIEF

Status: `ready_v1_5`

## 一句话定义

Short EUR 系统 v1.5 是一个基于 LSEG 延迟研究层与 IBKR 实时执行层的、`regime-aware thesis / event-driven execution` 的 PFTM 工作流；上层判断欧美相对宏观环境是否持续偏向 short EUR/USD，中下层通过 OIS 前端重定价、收益率曲线确认、EUR/USD 错价窗口与最终 EUR futures 执行票据完成分段式介入，默认自动运行，人工仅保留 `Gate Approval` 与 `Ticket Approval` 两个决策点。

## 目标

- 把研究层判断稳定转化为可持续更新的 `regime state`
- 把单次交易窗口稳定转化为可分段重启的 `episode state`
- 生成可量化的 `mispricing watchlist`
- 生成可解释的 `final gatekeeping`
- 生成可执行但不自动下单的 `risk ticket`

## PFTM 骨架

- macro-fundamental idea generation
- gatekeeping
- risk management
- execution signal generation

## 范围

- 单一策略：Short EUR
- thesis 类型：`regime-aware thesis / event-driven execution`
- 研究对象：EUR/USD spot + OIS + EU/US rates curve
- 执行对象：EUR futures front contract

## Regime / Episode 边界

- `regime_state` 表达中期宏观环境是否持续偏向 short EUR/USD
- `episode_state` 表达当前 regime 下的一次可交易窗口所处阶段
- `regime_state` 不等于当前可交易
- `EPISODE_EXHAUSTED` 不等于 `regime invalid`
- 一个 regime 下允许存在多个 episode
- 新 episode 必须来自新的 driver / mispricing window，不允许人工“续命”旧 episode

## 数据源分层

### LSEG Workspace API

- 研究层
- 信号层
- 复盘层
- live 模式下必须提供 `EUR/USD implied vol`
- 若 live 研究层拿不到 `EUR/USD implied vol`，M0 必须阻断，不允许正常继续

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
- `M1 Driver Pack`
- `M1.5 Regime Layer`
- `M2 Episode State Machine`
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
- 仅凭低波动率把 short EUR/USD 视为可自动续命的交易系统
- 为 live 模式新增手工 IV 输入表单
