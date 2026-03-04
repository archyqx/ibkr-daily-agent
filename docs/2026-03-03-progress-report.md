# IBKR Daily Agent 进度汇报（总分结构）

更新时间：2026-03-03

## 总览

- 当前阶段定位：已完成 **Data Services 事实层** 与基础工程化骨架，进入 **MVP 关键能力补齐** 阶段。
- 基于 `SPEC.md` 的 7 个服务分层评估，当前整体完成度约为 **20%（以可运行能力计）**。
- 本轮完成了 5 份并行分析（TradingAgents、OpenBB、Dexter、daily_stock_analysis、本仓库 LLM 简化影响），已形成可执行落地建议。
- 约束前提：坚持免费数据优先、暂不做限流、统一 CLI proxy 调用 LLM、宿主机 Docker infra 维持现状。

## 分项一：MVP 差距盘点（项目内）

### 1) 已具备

- 数据摄入与证据链基础：`services/data_services/`、`libs/data_services_domain/`、`libs/schemas/`。
- 数据库迁移与仓储基础：`infra/migrations/001-006*.sql`、`libs/db/repo.py`。
- 文档与协作约束：`AGENTS.md`、`docs/AGENTS.md`、分层 AGENTS 路由已建立。

### 2) 关键缺口

- 以下服务仍需从 0→1：`odds_engine`、`risk_engine`、`report_service`、`execution_engine`、`tca_engine`、`orchestrator`（定义见 `SPEC.md`）。
- 关键业务表仍未沉淀数据：`odds`、`reports`、`order_intents`、`fills`、`tca_metrics`（当前 0 行）。
- 已知技术债待修复：`services/data_services/app/routes.py` 解包逻辑、`libs/db/repo.py` 协议签名一致性、`docker-compose.yml` 服务引用有效性。

## 分项二：4 个开源项目集成评估

### 结论先行

- **首选落地组合**：`OpenBB + yfinance + 本地技术指标计算 + BM25 本地记忆`。
- **架构参考优先级**：TradingAgents（多 Agent 决策流） > Dexter（证据链与上下文压缩） > daily_stock_analysis（中文市场数据接入与日报链路）。

### 评估摘要

1. **TradingAgents（TauricResearch）**
   - 优势：LangGraph 分层 Agent（分析/辩论/交易/风控），`yfinance` 免费主干，`stockstats` 本地指标，BM25 免费记忆。
   - 对本项目价值：可直接迁移“研究对抗 + 风控裁决”流程到 `risk_engine`/`orchestrator`。
   - 参考：<https://github.com/TauricResearch/TradingAgents>

2. **OpenBB（OpenBB-finance）**
   - 优势：Python SDK 成熟，Pydantic 模型统一，Provider 抽象清晰，免费源覆盖面广（`yfinance`、`SEC`、`FINRA`、`ECB`、`OECD`、`IMF` 等）。
   - 对本项目价值：可作为 `data_services` 的补充数据平面，降低自建抓取成本。
   - 参考：<https://github.com/OpenBB-finance/OpenBB>

3. **Dexter（virattt）**
   - 优势：结果强制附带来源 URL、Scratchpad 上下文修剪、工具回退机制。
   - 对本项目价值：适合复用到 `report_service` 的“证据可追溯”与“长上下文控成本”。
   - 参考：<https://github.com/virattt/dexter>

4. **daily_stock_analysis（ZhuLinsen）**
   - 优势：中文市场免费源封装成熟（`efinance`、`akshare`、`yfinance`），日报生成与推送链路完整。
   - 对本项目价值：可借鉴 A 股数据 fallback 与“硬指标约束 + LLM 解释”模式。
   - 参考：<https://github.com/ZhuLinsen/daily_stock_analysis>

## 分项三：LLM 模块简化影响（项目内）

### 结论

- 采用“统一 CLI proxy API”是低风险改造：当前 `libs/llm` 主要被单元测试依赖，未深度接入 `apps/` 与 `services/` 主链路。

### 建议处理清单

- 可移除（按分析建议）：`libs/llm/router.py`、`libs/llm/rate_limit.py`、`libs/llm/budget.py`、`libs/llm/registry.py`、`libs/llm/ledger.py`、`libs/llm/stubs.py`。
- 需重构保留：`libs/llm/schemas.py`（请求/响应结构）、`libs/llm/token_estimator.py`（可选）、`libs/llm/__init__.py`（出口重置）。
- 测试影响：`tests/unit/test_router_selection.py`、`tests/unit/test_budget_manager.py` 需删除或改写。
- 数据库影响：`llm_usage` 将变为孤儿表，后续需新增迁移决定“保留归档”或“安全下线”。

## 分项四：下一步落地顺序（建议）

1. **M1 最小闭环优先**：先完成 `risk_engine`（规则加载+Gate evaluate）并接入 `orchestrator`，形成可判定的 Pre-Trade Gate。
2. **Data Plane 补强**：引入 OpenBB（优先 `yfinance`/`SEC`/`FRED`），建立免费源 fallback 顺序。
3. **LLM 简化实施**：以 CLI proxy 替代现有 provider/budget/rate-limit 模块，并清理对应测试与迁移策略。
4. **日报产出标准化**：在 `report_service` 固化“结论 + 证据链接 + 风险条款 + 可执行建议”模板。

## 关联路径（本仓）

- 规格：`SPEC.md`
- 数据服务：`services/data_services/`
- 领域层：`libs/data_services_domain/`
- LLM 模块：`libs/llm/`
- 仓储与聚合：`libs/db/repo.py`
- 迁移：`infra/migrations/`
- 参考中间文档：`docs/ikbr.md`、`docs/ikbr2.md`、`docs/project_onboarding_context.md`
