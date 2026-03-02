你现在接手一个 Python/FastAPI 项目，请先完成“上下文吸收 + 状态核对 + 可执行推进计划”，再开始改代码。

【项目位置】
- D:\dev\project\codex\ibkr-daily-agent

【必须先读的文件（按顺序）】
1) D:\dev\project\codex\ibkr-daily-agent\docs\project_onboarding_context.md
2) D:\dev\project\codex\ibkr-daily-agent\SPEC.md
3) D:\dev\project\codex\ibkr-daily-agent\docs\ingest.md
4) D:\dev\project\codex\ibkr-daily-agent\libs\data_services_domain\service.py
5) D:\dev\project\codex\ibkr-daily-agent\libs\data_services_domain\ingest.py
6) D:\dev\project\codex\ibkr-daily-agent\libs\db\repo.py
7) D:\dev\project\codex\ibkr-daily-agent\services\data_services\app\routes.py
8) D:\dev\project\codex\ibkr-daily-agent\infra\migrations\001_init.sql
9) D:\dev\project\codex\ibkr-daily-agent\infra\migrations\005_event_evidence_unique.sql
10) D:\dev\project\codex\ibkr-daily-agent\infra\migrations\006_evidence_versioning_unique.sql

【硬约束】
- 不要修改 docker-compose-data.yml
- 不要改写 SPEC.md
- migration 只能追加新文件，不能改历史 001..006
- repo 层必须保持 CRUD-thin（不放 dedup/canonicalize/credibility 业务规则）
- 业务规则只放 libs/data_services_domain/* 或 service/API 层

【你要先输出的内容（不要直接改代码）】
A) 当前状态摘要（最多 12 条）
B) 已完成 vs 未完成清单（对照 SPEC）
C) 风险清单（按 P0/P1/P2）
D) 下一步最小可执行计划（3~6 步，每步可在 30~90 分钟完成）
E) 你准备先做的第 1 步，以及会修改哪些文件

【然后再执行】
- 按你给出的第 1 步开始改代码
- 每改完一个文件，输出：DONE: <path> (<change>)
- 结束时输出：
  1) 修改文件列表
  2) 变更说明（按文件）
  3) 未解决问题
  4) 下一步建议（最多 3 条）

【当前优先级建议】
优先修复 data_services 查询 API 的契约一致性（routes 与 repo 的分页返回结构），确保不破坏现有 ingest 行为。
