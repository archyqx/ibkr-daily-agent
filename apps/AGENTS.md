# Apps 目录指南

本目录承载控制台与运维入口脚本；全局规则以根目录 `AGENTS.md` 为准。

## 哪里看
- 启动 DB 迁移：`apps/console/migrate_db.py`
- 本地样例摄入：`apps/console/ingest_sample.py`

## 怎么做
- 新增控制台入口时，保持 `python -m apps.console.<name>` 可直接执行。
- 入口脚本只做编排：读取设置、调用 `libs/` 领域函数，不在此堆业务规则。
- 输出保持可读且可机读（日志到 stdout，必要时打印关键 IDs）。

## 禁止做什么
- 不要在 `apps/` 中实现 dedup/canonicalize/credibility 等核心规则（应放 `libs/`）。
- 不要绕过 `libs/settings.py` 自行散落读取环境变量。
- 不要把一次性临时脚本长期留在 `apps/console/`。

## 常用命令
```bash
python -m apps.console.migrate_db
python -m apps.console.ingest_sample
```
