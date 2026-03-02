# data_services 服务指南

本目录是数据查询/摄入服务（FastAPI）。继承根规则与 `services/AGENTS.md`。

## 哪里看
- 应用入口：`services/data_services/app/main.py`
- 路由定义：`services/data_services/app/routes.py`
- 依赖注入：`services/data_services/app/deps.py`
- API 输出模型：`services/data_services/app/schemas.py`
- 游标工具：`services/data_services/app/utils.py`

## 怎么做
- 路由层保持薄：参数校验、调用 repo/domain、返回 schema。
- 通过 `deps.get_repo` 注入仓储，测试中用 override 替换。
- 涉及分页时沿用现有 cursor 编解码协议，保持前后兼容。
- ingest 语义改动需同步核对 `docs/ingest.md` 与 smoke 脚本断言。

## 禁止做什么
- 不要在路由层生成“未落库”的 event_ids/evidence_ids。
- 不要在服务层绕开 canonicalize 与 dedup 既有路径。
- 不要在未更新契约文档时改动外部可见 API 行为。

## 常用命令
```bash
cd services/data_services
poetry install
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
pytest /home/coral/ibkr-daily-agent/tests/unit/test_query_routes.py
```
