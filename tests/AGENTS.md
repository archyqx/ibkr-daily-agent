# Tests 目录指南

本目录管理 pytest 测试；命名与入口以 `pytest.ini` 为准。

## 哪里看
- 单元测试主目录：`tests/unit/`
- 路由测试样例：`tests/unit/test_query_routes.py`
- 配置/路由/预算相关测试：`tests/unit/test_settings_load.py`、`tests/unit/test_router_selection.py`、`tests/unit/test_budget_manager.py`

## 怎么做
- 新测试文件遵循 `test_*.py` 命名。
- 需要隔离外部依赖时优先使用 `monkeypatch` 与 fake repo。
- API 测试沿用 `FastAPI TestClient + dependency_overrides` 模式。
- 改动 ingest/dedup/canonicalize 时，补充对应单测与工具回归脚本验证。

## 禁止做什么
- 不要删除失败测试来“修复”问题。
- 不要让单测依赖真实外部服务（除专门 smoke 脚本外）。
- 不要在断言中使用模糊预期，确保失败信息可定位。

## 常用命令
```bash
pytest tests/unit/
pytest tests/unit/test_query_routes.py
```
