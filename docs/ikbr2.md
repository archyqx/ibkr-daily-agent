下面这份内容是**为“直接开启下一轮会话 + 无歧义接续 SEGMENT 2.0c”而写的**。
我会用**工程交接文档级别**来组织，确保下一个会话不用反复回忆上下文。

---

# 一、项目当前状态摘要（Snapshot）

## 1️⃣ 项目目标（截至 SEGMENT 2.0b）

构建 **Data Services（事实层）** 的可运行纵切面（Console + FastAPI）：

* 接收 RSS/JSON 结构化输入
* 进行 **URL canonicalization + dedup_key 生成**
* 写入三张核心表：

  * `events`（事实事件）
  * `evidence`（证据）
  * `event_evidence`（多对多关联）
* 支持 **幂等 ingest**
* 返回 **可观测 ingest 结果**（计数 + item 级映射）

---

## 2️⃣ 当前系统运行状态（已验证）

### API

* `POST /ingest/rss-json`
* OpenAPI /docs 可访问
* Schema 已更新，包含 `items_out`

### Console

* `python -m apps.console.ingest_sample` 正常运行
* 可打印：

  * event_ids
  * evidence_ids
  * items_out count

### Smoke / DB 校验

* `python -m tools.ingest_smoke` ✅ 全绿
* `python -m tools.db_consistency_check`：

  * orphan / mismatch 全为 0
  * trailing slash 历史脏数据已清理

---

## 3️⃣ 数据结构（当前事实）

### events

* dedup_key 唯一索引已生效
* 重复 ingest 不会新增 event

### evidence

* **已完成历史重复清理**
* **已成功建立 UNIQUE(url_canonical, content_hash)**
  → B+（版本化 evidence 幂等）生效

### event_evidence

* UNIQUE(event_id, evidence_id) 生效
* 重复 ingest 不会膨胀关联表

---

## 4️⃣ 当前 ingest 行为（稳定语义）

### 同一 payload 重复 ingest：

| 指标                | 结果                                 |
| ----------------- | ---------------------------------- |
| events_inserted   | 0                                  |
| events_skipped    | N                                  |
| evidence_inserted | **0（在 unique index 后）**            |
| links_created     | 0                                  |
| items_out         | 返回真实 DB 复用的 event_id / evidence_id |

### items_out 结构（已上线）

```json
{
  "input_url": "...",
  "canonical_url": "...",
  "dedup_key": "...",
  "event_id": "...",
  "evidence_id": "...",
  "event_created": false
}
```

---

# 二、已确定结论（Design Decisions Locked In）

## ✅ 1️⃣ Evidence 去重策略：B+（版本化）

**采用：**

```
UNIQUE(url_canonical, content_hash)
```

**含义：**

* 相同内容 → 幂等
* 内容变化（hash 变）→ 新 evidence（可追踪内容漂移）

这是：

* 合规 / 审计友好
* 比“强行 A（全历史留存）”工程复杂度低
* 后期可自然升级为 A（加 prev_evidence_id / version）

---

## ✅ 2️⃣ canonicalization 结论

* 去尾斜杠已作为 canonical 规则
* 历史尾斜杠脏数据已人工/SQL 清理
* 不再为单条历史数据引入复杂迁移逻辑（正确）

---

## ✅ 3️⃣ contracts / schemas 分层原则

* **Domain（contracts.py）**：

  * 只使用 Python 原生类型（str / UUID / dict）
* **API（schemas/ingest.py）**：

  * Pydantic 校验
  * 明确对外返回结构
* `items_out` 在 domain 内以 dict 形式收集，API 层序列化

---

## ✅ 4️⃣ 幂等保证层级（三重）

1. **代码逻辑**（dedup_key / canonical_url）
2. **DB UNIQUE 索引**
3. **Smoke Test 回归**

---

# 三、当前进度定位（你现在在哪）

你现在已经完成：

* ✔ SEGMENT 2.0b（数据事实层纵切面）
* ✔ P0 / P1 全部收口
* ✔ 数据一致性与幂等已落到 DB 层
* ✔ items_out 可观测性补齐
* ✔ smoke test 成为回归护栏

👉 **可以非常明确地说：SEGMENT 2.0b 已完成并可冻结**

---

# 四、未解决问题（明确进入 SEGMENT 2.0c）

以下全部是 **非阻塞问题**，但属于下一阶段能力：

---

## 🔹 1️⃣ Evidence 版本演进（B → A 的可能升级）

**未做（有意识保留）：**

* prev_evidence_id
* version / diff
* 内容漂移分析

**现状：**

* B+ 已经足够 MVP / 第一阶段

---

## 🔹 2️⃣ 事件级时间/权重规则

* event_time 取 published_at / earliest evidence
* 多 evidence 时如何排序、衰减、权重
  → 属于 **策略层，不是事实层**

---

## 🔹 3️⃣ Data Services 的“只读查询 API”

* 目前只有 ingest
* 尚未提供：

  * 查询某 event 的证据链
  * 查询某 ticker 的事件时间线

---

## 🔹 4️⃣ Metrics / 可观测性增强

* 已有 Prometheus endpoint
* 未细分：

  * dedup hit rate
  * evidence reuse rate
  * ingest latency bucket

---

# 五、SEGMENT 2.0c：整体目标与拆分建议

> **目标定义一句话：**
> 把 Data Services 从“能 ingest”升级为“可被策略/分析层稳定消费”。

---

## 🎯 SEGMENT 2.0c 总目标

> **Query-first Data Services（事实层查询能力 + 稳定接口）**

---

## 📦 建议拆成 4 个子段（每段 ~5–10 文件）

---

### 2.0c-1：只读查询 API（强烈建议优先）

**目标：**

* 提供 event / evidence 的查询接口

**典型接口：**

* `GET /events/{event_id}`
* `GET /events/{event_id}/evidence`
* `GET /tickers/{ticker}/events?from=&to=`

**影响文件：**

* services/data_services/app/routes.py
* libs/db/repo.py（只读）
* libs/schemas/event.py / evidence.py

---

### 2.0c-2：证据链结构化输出

**目标：**

* 明确证据顺序、时间、来源权重

**新增字段（只读）：**

* evidence_rank
* is_primary
* retrieved_at / published_at diff

---

### 2.0c-3：Metrics & SLA

**目标：**

* 把 ingest 行为量化

**指标示例：**

* ingest_items_total
* ingest_evidence_reused_total
* ingest_latency_ms_bucket

---

### 2.0c-4：为策略层准备稳定 Contract

**目标：**

* 明确“事实层保证什么、不保证什么”

产出：

* `docs/data_services_contract.md`
* 明确：

  * 幂等定义
  * 时间语义
  * 版本语义

---

# 六、交接给下一会话的「一句话指令」

> **“我们已完成 SEGMENT 2.0b，数据事实层 ingest + 幂等 + 可观测性已锁定，现在要进入 SEGMENT 2.0c，从 Query API 开始，把 Data Services 变成策略层可依赖的事实源。”**

---

如果你愿意，**下一轮我可以直接从 `2.0c-1 查询 API` 开始给你出：**

* 路由清单
* schema 草案
* repo 查询接口
* smoke / contract test 设计

你现在这个工程状态，非常适合进入“真正的系统阶段”。
