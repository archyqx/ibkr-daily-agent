# Libs 目录指南

本目录是核心领域层（schema、db、policy、llm、ingest 领域逻辑）。根规则优先。

## 哪里看
- 数据摄入领域：`libs/data_services_domain/`
- 数据库仓储与迁移执行：`libs/db/`
- LLM 路由/预算：`libs/llm/`
- 策略与门控：`libs/policy/`
- 统一数据模型：`libs/schemas/`

## 怎么做
- 业务规则集中在本目录；`apps/` 和 `services/` 只做编排与适配。
- 优先复用现有模块边界：`schemas` 定义结构，`db` 负责持久化，`*_domain` 负责流程。
- 修改 schema 时，同步检查受影响的 repo 查询、API schema 与单测。

## 禁止做什么
- 不要在 `db/repo` 放入高层业务策略（保持 CRUD-thin）。
- 不要在子模块重复定义同名 schema（统一在 `libs/schemas/`）。
- 不要跳过证据链约束：报告结论必须可追溯 `evidence_id`（见 `SPEC.md`）。

## 常用命令
```bash
pytest tests/unit/
python tools/db_consistency_check.py
python tools/canonicalization_regression.py
```
