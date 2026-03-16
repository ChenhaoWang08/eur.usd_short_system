下面是一份可直接贴给 Codex 的 GitHub Issue 。

⸻

GitHub Issue

修复 LSEG OIS RIC 缺失导致 live 研究层硬失败

背景

当前 live 自动接数路径已经验证：
	•	不是 LSEG_APP_KEY 问题
	•	不是 TWS / IB Gateway 连接问题
	•	提权后 LSEG 会话可以正常打开
	•	流程在研究层提前报错退出，尚未进入 IBKR 执行层

当前报错为：

ValueError: ecb_ois_3m_change_bp could not be fetched automatically because no LSEG RIC is configured.

已定位到：
	•	lseg_workspace.py:263
	•	4 个 OIS 变动字段被 live adapter 强制要求自动拉取
	•	但对应默认 LSEG RIC 均为 None
	•	配置定义位置：lseg_workspace.py:57

受影响字段：
	•	ecb_ois_3m_change_bp
	•	fed_ois_3m_change_bp
	•	ecb_ois_1y_change_bp
	•	fed_ois_1y_change_bp

⸻

问题定义

当前问题不是外部连接失败，而是 LSEG OIS instrument mapping / configuration 缺失 导致的研究层硬失败。

现状存在三个工程问题：
	1.	配置问题被当成运行时异常处理
	•	默认 RIC 为 None
	•	代码直接抛 ValueError
	•	导致 live 流程在研究层硬退出
	2.	OIS RIC discovery 缺失
	•	系统当前没有正式的 instrument discovery / mapping 流程
	•	无法确认这 4 个业务字段对应的 LSEG instrument / RIC
	3.	instrument retrieval 与 bp change 计算未分离
	•	当前看起来是直接试图获取 *_change_bp
	•	更稳妥的做法通常是：
	•	先获取底层 OIS quote / level
	•	再在代码中计算 change_bp

⸻

目标

修复 live 研究层因 OIS RIC 缺失而硬失败的问题，并将 OIS 取数从“默认空配置 + 直接异常退出”改造成：
	•	显式配置
	•	可发现（discoverable）
	•	可审计
	•	可降级 / 可阻断
	•	不允许静默猜测生产 RIC

⸻

预期行为

live 模式
	1.	若 4 个 OIS RIC 已配置且可访问：
	•	正常拉取对应数据
	•	继续研究层流程
	2.	若 4 个 OIS RIC 未配置：
	•	不应以裸 ValueError 形式直接崩溃
	•	应输出：
	•	结构化错误码
	•	结构化日志
	•	明确的 blocking / degraded 语义
	•	行为必须与当前系统策略一致
	3.	不允许：
	•	静默猜测 RIC
	•	静默使用 fixture 冒充 live
	•	静默跳过 OIS 字段而继续给出正常 thesis 结论

replay / fixture 模式
	•	现有 sample payload / fixture 行为可保留，用于测试与回归
	•	但不得伪装为 live

⸻

范围（Scope）

需要改动
	•	lseg_workspace.py
	•	与 LSEG instrument mapping 相关的配置层
	•	必要的错误码 / 日志
	•	必要的测试
	•	新增一个 discovery 工具/脚本

不要改动
	•	不要改 M2–M6 业务逻辑
	•	不要新增人工审批点
	•	不要新增新的 live 手工市场输入表单
	•	不要擅自写死未经确认的生产 RIC
	•	不要把这个 issue 扩成整套 fair_value / event bridge 重构

⸻

需要实现的内容

1. 将 4 个 OIS RIC 变成正式配置项

至少支持以下配置键：
	•	ECB_OIS_3M_RIC
	•	FED_OIS_3M_RIC
	•	ECB_OIS_1Y_RIC
	•	FED_OIS_1Y_RIC

要求：
	•	通过配置 / env / mapping 文件注入
	•	不再使用默认 None + 直接 ValueError 作为最终行为
	•	缺失时进入明确的错误处理路径

⸻

2. 增加 OIS RIC discovery 工具

新增一个 discovery utility，例如：

python3 -m short_eur_system.tools.discover_ois_rics

功能要求：
	•	查询与以下语义最接近的候选 instrument / RIC：
	•	ECB 3M OIS
	•	Fed 3M OIS
	•	ECB 1Y OIS
	•	Fed 1Y OIS
	•	输出候选列表，至少包括：
	•	instrument name
	•	RIC
	•	tenor
	•	currency
	•	quote availability
	•	当前账号是否可访问
	•	不要自动把候选结果直接写入生产配置

⸻

3. 分离 “instrument retrieval” 与 “change_bp calculation”

优先评估以下实现路径：
	•	从 LSEG 获取底层 OIS quote / level
	•	在代码中统一计算：
	•	ecb_ois_3m_change_bp
	•	fed_ois_3m_change_bp
	•	ecb_ois_1y_change_bp
	•	fed_ois_1y_change_bp

如果当前架构更适合直接获取变化值字段，也需要在审计说明里解释原因。

⸻

4. 明确 blocking / degraded 语义

请先审计并回答：
	•	这 4 个 OIS 字段对当前 M1/M2 逻辑是否属于必需输入
	•	若缺失，应：
	•	blocking
	•	还是 degraded
	•	该语义必须与现有系统策略保持一致，并写入日志/输出

不要自行拍脑袋决定，先审计后实现。

⸻

5. 增加结构化日志与错误码

至少补充：

错误码建议
	•	LSEG_OIS_RIC_MISSING
	•	LSEG_OIS_RIC_UNRESOLVED
	•	LSEG_OIS_FETCH_FAILED
	•	LSEG_OIS_SOURCE_UNAVAILABLE

结构化日志至少包含
	•	field_name
	•	configured_ric
	•	fetch_mode (live / replay)
	•	source_tag
	•	timestamp
	•	error_code
	•	blocking / degraded decision
	•	reason

⸻

验收标准（Acceptance Criteria）

A. 配置行为
	•	缺失 OIS RIC 时，不再只是抛裸 ValueError
	•	改为可审计的结构化失败路径

B. discovery 能力
	•	存在一个可运行的 OIS RIC discovery 脚本/工具
	•	可以输出候选 RIC，而不是要求人工盲猜

C. live 行为
	•	live 模式下：
	•	已配置 RIC -> 正常研究层取数
	•	未配置 RIC -> 明确 blocking / degraded
	•	不得静默猜测生产 RIC

D. replay 行为
	•	replay / fixture 仍可运行
	•	不会伪装成 live

E. 测试

至少新增/更新以下测试：
	1.	live + all OIS RIC configured
	2.	live + one OIS RIC missing
	3.	live + all OIS RIC missing
	4.	replay + fixture payload still works
	5.	discovery utility returns candidate list / empty-but-valid result

F. 交付文档

提交一份简短审计说明，回答：
	1.	这 4 个字段当前是否 truly blocking
	2.	当前实现是直接取 change 还是取 level 后计算
	3.	最终配置方案是什么
	4.	discovery 流程如何使用

⸻

需要交付的内容（Deliverables）
	1.	最小代码补丁
	2.	OIS RIC 配置方案
	3.	discovery 工具/脚本
	4.	更新后的测试
	5.	最小复现命令
	6.	审计说明 markdown
	7.	回滚说明

⸻

复现命令

请在 issue 处理时给出当前最小复现命令，以及修复后的验证命令。

示例格式：

python3 -m short_eur_system --mode live ...
python3 -m short_eur_system.tools.discover_ois_rics
pytest ...


⸻

回滚要求

本次改动必须可回滚。

至少说明：
	•	如何关闭新逻辑
	•	如何回退到当前行为
	•	回滚后 replay / fixture 是否仍然可用

⸻

禁止事项

请不要：
	•	直接硬编码未经确认的生产 RIC
	•	静默使用猜测值
	•	用 fixture 冒充 live
	•	顺手改 M2–M6
	•	新增 live 手工市场输入表单
	•	绕开日志与错误码

⸻

建议回复结构

请按以下结构回复处理结果：
	1.	current behavior
	2.	root cause / code path
	3.	proposed minimal patch
	4.	files changed
	5.	tests added/updated
	6.	reproduction commands
	7.	rollback notes
	8.	residual risks

⸻

如果你要，我可以继续把这份 issue 再压成一个更短的 “可直接贴到 GitHub 新建 issue 输入框的精简版”。