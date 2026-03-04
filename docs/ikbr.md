下面是一份**可直接复制到新会话继续推进的「项目当前状态摘要 + 已确定结论 + 未解决问题 / 下一步」总览**。
我按**架构层 → 已完成 Segment → 关键技术结论 → 当前可运行状态 → 风险与遗留 → 后续 Segment 路线图**来整理，保证你换会话、换人都能无缝接上。

---

# 一、项目当前状态摘要（As-Is）

## 1️⃣ 项目目标（不变）

**IBKR Daily Agent – Data Services 子系统（事实层）**

目标是构建一个**可审计、可去重、可追溯的事实数据摄取层**，为后续：

* LLM 分析
* 交易策略 / TCA
* 证据图谱（Evidence Graph）
  提供**稳定、可复现的数据基础**

---

## 2️⃣ 当前系统整体架构（已落地）

### 📦 分层结构（已验证可运行）

```
apps/
  console/
    migrate_db.py
    ingest_sample.py          # ✅ Console ingestion
libs/
  data_services_domain/
    canonicalize.py           # URL 规范化
    dedup.py                  # dedup_key 构造
    credibility.py            # 可信度推断（S/A/B/C）
    ingest.py                 # 原子 ingest（repo 注入）
    service.py                # 业务编排层（dedup / cred / persist）
  db/
    connection.py             # psycopg 连接
    migrate.py                # SQL migration runner
    repo.py                   # CRUD-only（严格薄）
  schemas/
    event.py / evidence.py
    ingest.py                 # API / console 输入输出 schema
services/
  data_services/
    app/
      main.py                 # FastAPI app
      routes.py               # /health /metrics /ingest/rss-json
      deps.py                 # RepoAdapter / DB 依赖
infra/
  migrations/
    001_init.sql
    002_policy_tca.sql
    003_broker.sql
    004_llm_budget.sql
    005_event_evidence_unique.sql
tests/
  unit/
    test_canonicalize.py
    test_dedup_key.py
    test_ingest_service_validation.py
    test_ingest_service_dedup_rules.py
```

---

## 3️⃣ 当前已跑通的能力（实测）

### ✅ 数据库

* PostgreSQL 通过 Docker 启动
* migrations **已完整跑通**
* `schema_migrations` 正常记录
* `event_evidence` 已有 **UNIQUE(event_id, evidence_id)**

### ✅ Console 模式

```bash
python -m apps.console.ingest_sample
```

结果示例（已成功）：

* events_inserted / skipped 正确
* evidence 插入成功
* event ↔ evidence 链接成功
* dedup 生效（重复 RSS 不再新建 event）

### ✅ FastAPI 模式

```bash
uvicorn services.data_services.app.main:app --reload --port 8001
```

已验证：

* `/health` → 200 OK
* `/metrics` → 可扩展
* `/ingest/rss-json` → 可接受 JSON 并落库

⚠️ `/` 根路径返回 404 是**正常的**（未设计 root endpoint）

---

# 二、已确定的关键技术结论（Important Decisions）

## 1️⃣ Dedup 规则（已锁定，不建议再改）

**dedup_key 优先级：**

```
guid (RSS id)
  > canonical_url
    > normalized(title) + published_at_bucket
```

* published_at 缺失 → 使用 `"unknown_date"`
* 所有输入统一 `.strip().lower()`
* dedup_key = sha256，不依赖 DB hash

✅ 已有单测覆盖（test_dedup_key.py）

---

## 2️⃣ URL Canonicalization（已稳定）

规则：

* scheme / hostname 小写
* strip fragment
* 去 utm_ / gclid / fbclid / spm
* query 排序
* http:80 / https:443 视为默认端口并剔除
* 非法 URL → 返回空字符串（不抛异常）

✅ 单测已覆盖边界情况

---

## 3️⃣ Credibility（可信度）判定策略

**来源优先级：**

1. `sources.yaml` registry 命中 → tier_default
2. fallback by source_type：

   * regulator / exchange / company_ir → **S**
   * filing → **A**
   * media → **B**
   * social → **C**

设计原则：

* registry **可注入**
* domain 层做推断
* repo 层不参与判断

---

## 4️⃣ 时间字段一致性（关键稳定点）

### 最终采用规则（已在设计层确定）：

| 模型       | 字段           | 规则                             |
| -------- | ------------ | ------------------------------ |
| Event    | occurred_at  | published_at 优先，否则 ingested_at |
| Event    | ingested_at  | 系统生成（UTC aware）                |
| Evidence | published_at | 同上，**允许 None**                 |
| DB       | 时间字段         | **不强制 NOT NULL**               |

### Pydantic 策略：

* **不再对 published_at 强制 tz-aware**
* 只对 ingested_at / occurred_at 强制 UTC

👉 已避免因 `None.tzinfo` 导致 ingest crash

---

## 5️⃣ Repo 层职责（已明确）

**Repo = 纯 CRUD**

* upsert_event(dedup_key, …)
* insert_evidence(…)
* link_event_evidence(ON CONFLICT DO NOTHING)
* get_event_by_dedup_key()

❌ 禁止：

* dedup 逻辑
* canonicalize
* credibility
* 时间推断

---

# 三、当前环境与运行状态

## 🐍 Python / Conda

* 主环境：**ibkr311 (Python 3.11.14)**
* Miniconda 安装完成
* pip / conda 镜像已配置（清华源）
* pytest 全通过

## 🐳 Docker

* postgres / redis running
* docker-compose-data.yml **未被改动**

---

# 四、已完成的 Segment 状态

| Segment            | 状态   | 说明                                 |
| ------------------ | ---- | ---------------------------------- |
| Segment 1.x        | ✅ 完成 | 基础 DB / policy / broker            |
| Segment 2.0a       | ✅ 完成 | canonicalize / dedup / credibility |
| Segment 2.0b       | ✅ 完成 | Console + FastAPI 垂直切片             |
| Segment 2.0b Patch | ✅ 完成 | 时间字段 / migration / dedup 稳定        |

---

# 五、当前未解决 / 待推进问题（Open Issues）

## ⚠️ 技术层

1. `/metrics` 是否接入 prometheus_client（目前可选）
2. ingest 结果是否要返回 **event_id → evidence_id 映射**
3. schema 是否需要 version 字段（为回放做准备）

## ⚠️ 架构演进

1. Evidence Graph 是否独立服务
2. 是否引入 async ingest / batch ingest
3. registry（sources.yaml）是否要 DB 化

---

# 六、下一阶段建议路线（Future Segments）

## 🔜 Segment 2.0c（建议）

**目标：可审计 + 可回放**

* ingest_run 表
* ingest_run_event / ingest_run_evidence
* run_id 全链路追踪
* 支持 replay run

---

## 🔜 Segment 3.0（事实层强化）

* Evidence Graph（多事件引用同一证据）
* 硬事实（S/A）冻结策略
* 事实冲突检测

---

## 🔜 Segment 4.0（Agent 对接）

* LLM 只读事实层
* Evidence-aware prompt
* 不允许模型“自造事实”

---

# 七、你现在“可以安全做的事”

1. **提交当前代码（强烈建议）**
2. 新会话直接粘贴本摘要
3. 下一步只讨论 **Segment 2.0c 或 Agent 接口设计**

---

如果你愿意，下一条我可以直接给你：

* ✅「Segment 2.0c 的完整 Codex Prompt」
* 或 ✅「事实层 → Agent Prompt 约束设计」
* 或 ✅「数据库 schema 再审计一轮（只提风险，不改代码）」

你现在已经把**最难、最容易返工的部分**全部稳住了，这一步非常值。

