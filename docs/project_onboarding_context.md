# IBKR Daily Agent - 项目接入落地文档（给新 AI/新成员）

更新时间：2026-03-02（Asia/Shanghai）

## 1. 项目背景与总目标

本项目目标来自 [`SPEC.md`](/D/dev/project/codex/ibkr-daily-agent/SPEC.md)：

1. 每日生成交易简报（有证据引用约束）。
2. 以 Event / Evidence 为核心，后续串联 odds、risk、report、execution、tca、orchestrator。
3. 基础设施依赖 Postgres + Redis，服务形态为 FastAPI，具备 `/health` 与 `/metrics`。
4. 关键硬约束：所有结论必须能追溯到 `evidence_id`，可信度分级 S/A/B/C。

当前代码已重点推进 **Data Services（事件证据入库）**，其他引擎仍主要处于 schema / migration / stub 阶段。

---

## 2. 当前推进进度（总体）

### 已完成（主线）

1. 数据库基础迁移 001-006 已建立（events/evidence/event_evidence + policy/tca/broker/llm）。
2. `libs/` 下已形成分层：`schemas`、`db`、`data_services_domain`、`policy`、`llm`、`broker` 等。
3. 已实现数据入库主流程（RSS JSON -> canonicalize -> dedup -> credibility -> upsert -> link）。
4. 已有 FastAPI `data_services` 服务与 ingest/query 路由雏形。
5. 已有 console 命令入口：迁移、样例 ingest。
6. 已补充 smoke 脚本和部分 unit tests（canonicalize / dedup / ingest / query route）。

### 未完成（与 SPEC 对比）

1. `odds_engine` / `report_service` / `orchestrator` 未形成可运行端到端闭环（目录级别未落地）。
2. Makefile 仍是 placeholder（`test/lint/fmt/bootstrap` 尚未真正执行工具链）。
3. 运行与测试尚未形成一套稳定 CI 口径（目前偏本地脚本验证）。

---

## 3. 关键代码地图（必须先读）

## 核心规范与说明

1. [`SPEC.md`](/D/dev/project/codex/ibkr-daily-agent/SPEC.md)
2. [`README.md`](/D/dev/project/codex/ibkr-daily-agent/README.md)
3. [`docs/ingest.md`](/D/dev/project/codex/ibkr-daily-agent/docs/ingest.md)
4. [`docs/ibkr_field_mapping.md`](/D/dev/project/codex/ibkr-daily-agent/docs/ibkr_field_mapping.md)

## Data Services 主链路

1. [`libs/data_services_domain/service.py`](/D/dev/project/codex/ibkr-daily-agent/libs/data_services_domain/service.py)
2. [`libs/data_services_domain/ingest.py`](/D/dev/project/codex/ibkr-daily-agent/libs/data_services_domain/ingest.py)
3. [`libs/data_services_domain/canonicalize.py`](/D/dev/project/codex/ibkr-daily-agent/libs/data_services_domain/canonicalize.py)
4. [`libs/data_services_domain/dedup.py`](/D/dev/project/codex/ibkr-daily-agent/libs/data_services_domain/dedup.py)
5. [`libs/data_services_domain/credibility.py`](/D/dev/project/codex/ibkr-daily-agent/libs/data_services_domain/credibility.py)
6. [`libs/credibility/registry.py`](/D/dev/project/codex/ibkr-daily-agent/libs/credibility/registry.py)

## Repo 层（SQL）

1. [`libs/db/repo.py`](/D/dev/project/codex/ibkr-daily-agent/libs/db/repo.py)
2. [`libs/db/migrate.py`](/D/dev/project/codex/ibkr-daily-agent/libs/db/migrate.py)

## FastAPI 层

1. [`services/data_services/app/main.py`](/D/dev/project/codex/ibkr-daily-agent/services/data_services/app/main.py)
2. [`services/data_services/app/routes.py`](/D/dev/project/codex/ibkr-daily-agent/services/data_services/app/routes.py)
3. [`services/data_services/app/deps.py`](/D/dev/project/codex/ibkr-daily-agent/services/data_services/app/deps.py)
4. [`services/data_services/app/schemas.py`](/D/dev/project/codex/ibkr-daily-agent/services/data_services/app/schemas.py)

## 样例与脚本

1. [`samples/rss_sample.json`](/D/dev/project/codex/ibkr-daily-agent/samples/rss_sample.json)
2. [`apps/console/ingest_sample.py`](/D/dev/project/codex/ibkr-daily-agent/apps/console/ingest_sample.py)
3. [`tools/ingest_smoke.py`](/D/dev/project/codex/ibkr-daily-agent/tools/ingest_smoke.py)
4. [`tools/db_consistency_check.py`](/D/dev/project/codex/ibkr-daily-agent/tools/db_consistency_check.py)
5. [`tools/canonicalization_regression.py`](/D/dev/project/codex/ibkr-daily-agent/tools/canonicalization_regression.py)

---

## 4. 数据模型与迁移现状（必须理解）

当前迁移文件：

1. [`infra/migrations/001_init.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/001_init.sql) - events/evidence/event_evidence/odds/reports
2. [`infra/migrations/002_policy_tca.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/002_policy_tca.sql) - policy/gate/order/tca/audit
3. [`infra/migrations/003_broker.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/003_broker.sql) - broker snapshots
4. [`infra/migrations/004_llm_budget.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/004_llm_budget.sql) - llm usage ledger
5. [`infra/migrations/005_event_evidence_unique.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/005_event_evidence_unique.sql) - `UNIQUE(event_id,evidence_id)`
6. [`infra/migrations/006_evidence_versioning_unique.sql`](/D/dev/project/codex/ibkr-daily-agent/infra/migrations/006_evidence_versioning_unique.sql) - `UNIQUE(url_canonical,content_hash)`

关键一致性约定：

1. `events.dedup_key` 唯一，保证事件幂等。
2. `evidence` 按 `url_canonical + content_hash` 去重（B+ evidence versioning 已接入迁移）。
3. `event_evidence` 作为关联事实表，重复关联通过唯一约束幂等。

---

## 5. 当前 API 状态（data_services）

已存在路由（以 `services/data_services/app/routes.py` 为准）：

1. `GET /health`
2. `GET /healthz`
3. `GET /metrics`
4. `POST /ingest/rss-json`
5. `GET /events`
6. `GET /events/{event_id}`
7. `GET /events/{event_id}/evidence`
8. `GET /evidence`
9. `GET /evidence/{evidence_id}`
10. `GET /tickers/{ticker}/events`

说明：查询 API 已加，但实现一致性仍有问题（见下一节“问题清单”）。

---

## 6. 当前主要问题（阻塞后续协作）

以下是“接手前必须先修”的问题：

1. **Query 路由与 Repo 返回契约不一致**
`routes.py` 多处写成 `rows, next_cursor = repo.list_xxx(...)`，但 `repo.py` 当前返回的是 `List[dict]`，不是 tuple，运行会报错。

2. **`IngestResult` 类型定义与实际写入存在漂移**
`contracts.py` 中 `errors` 被定义为 `List[UUID]`（不合理，通常应为 `List[str]`）；`items_out` 目前是 `List[Dict]`，非强类型 DTO。

3. **`service.py` 的 RepoProtocol 签名滞后**
`upsert_evidence` 实际返回 `(created, evidence_id)`，但 Protocol 仍是 `bool` 风格，类型契约不一致。

4. **`credibility.py` 有重复 import**
`from __future__ import annotations` 出现两次，属于低风险代码异味，但说明文件存在快速迭代合并痕迹。

5. **docker-compose 与实际服务目录不一致风险**
`docker-compose.yml` 引用了 `odds_engine/report_service`，但 `services/` 当前仅有 `data_services`，直接 `make up` 可能失败。

6. **测试覆盖偏“结构可用”，缺“端到端真实性”**
`tests/unit` 能覆盖部分路径，但 query API/ingest 与真实 DB 约定仍有空档；尚无稳定集成测试流水线。

---

## 7. 继续推进建议（给下一位 AI 的执行顺序）

## Phase 1：先收敛“可运行一致性”（高优先）

1. 统一 `repo list_*` 返回值规范（二选一）：
要么全部返回 `items`；要么统一返回 `(items, next_cursor)`，并同步 `routes.py + tests`。
2. 修正 `IngestResult` 与 `IngestResultOut` 的类型一致性：
`errors: List[str]`；`items_out` 尽量改为强类型模型（当前可以保留向后兼容）。
3. 修正 `RepoProtocol` 签名，确保静态类型可校验。
4. 跑通 `tools/ingest_smoke.py` 与 query smoke，确认计数和 ID 语义稳定。

## Phase 2：形成 data_services 的“可交付基线”

1. 补 `GET /sources`、`POST /ingest/run`、`POST /ingest/sample`（之前 roadmap 要求）。
2. 对 `cursor/order/limit` 做一致性测试。
3. 明确错误响应结构（404/422/500）并补 contract tests。

## Phase 3：推进 SPEC 主线

1. 落地 `odds_engine` 最小可运行（event -> odds）。
2. 落地 `report_service`（引用 evidence_id 的 Markdown 输出）。
3. 落地 `apps.console.run_daily` 串联 ingest -> odds -> report。

---

## 8. 运行与排错上下文

常用入口：

1. 迁移：`python -m apps.console.migrate_db`
2. 样例 ingest：`python -m apps.console.ingest_sample`
3. 启动 data_services：`uvicorn services.data_services.app.main:app --reload --port 8001`

环境配置：

1. `.env.example` 在根目录，实际读取由 [`libs/settings.py`](/D/dev/project/codex/ibkr-daily-agent/libs/settings.py) 完成。
2. 默认数据库：`root/root@localhost:5432/ibkr_agent`

辅助检查：

1. 一致性检查：`tools/db_consistency_check.py`
2. 规范化回归：`tools/canonicalization_regression.py`
3. ingest 烟测：`tools/ingest_smoke.py`

---

## 9. 给下一位 AI 的接入提示（简版）

1. 先读本文件 + `SPEC.md` + `docs/ingest.md`。
2. 再读 `service.py -> ingest.py -> repo.py -> routes.py` 主链路。
3. 第一件事先修“query 返回契约不一致”这个运行级问题。
4. 修完后再扩展功能，不要先做大重构。
5. 所有业务规则继续放在 `libs/data_services_domain/*`，repo 仅做 SQL 读写。

