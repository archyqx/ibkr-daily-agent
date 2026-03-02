# Migrations 目录指南

本目录存放 SQL 迁移脚本与迁移约束；与数据安全直接相关。

## 哪里看
- 迁移脚本目录：`infra/migrations/`
- 执行入口：`apps/console/migrate_db.py`
- 执行实现：`libs/db/migrate.py`

## 怎么做
- 仅追加新迁移文件，保持编号递增与语义清晰。
- 每个迁移都要包含可验证结果与必要的回滚思路。
- 变更前后至少跑一次一致性检查脚本，确认无孤儿引用。

## 禁止做什么
- 不要修改已落地历史迁移（除明确迁移修复流程外）。
- 不要把业务规则硬编码进迁移脚本；迁移只处理 schema/data 修复。
- 不要在并线中同时改同一迁移脚本。

## 常用命令
```bash
python -m apps.console.migrate_db
python tools/db_consistency_check.py
```
