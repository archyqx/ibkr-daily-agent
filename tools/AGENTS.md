# Tools 目录指南

本目录是回归与运维校验脚本，不是业务实现层。

## 哪里看
- 摄入烟雾：`tools/ingest_smoke.py`
- DB 一致性检查：`tools/db_consistency_check.py`
- URL 规范化回归：`tools/canonicalization_regression.py`

## 怎么做
- 脚本要可独立执行，并明确打印前置条件与失败原因。
- 与数据库交互时，优先只读校验；写入行为应最小且可重复。
- 断言信息要直指问题根因，便于 CI/人工快速定位。

## 禁止做什么
- 不要在工具脚本里引入线上副作用操作（批量删除/不可逆更新）。
- 不要把业务核心逻辑迁入脚本（应回归 `libs/`）。
- 不要依赖隐式环境；必须给出默认或显式 env 说明。

## 常用命令
```bash
python tools/db_consistency_check.py
python tools/ingest_smoke.py
python tools/canonicalization_regression.py
```
