## 变更概述
- 变更目的：
- 影响范围：
- 风险级别（低/中/高）：

## Git 协作执行清单（短版）
- [ ] 本次变更不在 `main` 直接开发（使用 `feature/*` 或 `fix/*`）
- [ ] 未使用 `git rebase`，未对 `main` 执行 `push --force`
- [ ] 已执行 `git fetch origin` 并确认分叉状态
- [ ] 同步主线仅使用 `merge origin/main`（如需要）
- [ ] 未使用 `git add -A`，仅精确暂存目标文件
- [ ] 提交前已执行 `git status --porcelain`
- [ ] 提交前已执行 `git diff --name-only --cached`
- [ ] 子模块无 `-dirty` 状态，或已单独隔离处理
- [ ] 若使用 stash，已命名且在独立分支拆分处理

## 验证与证据
- 单元测试：
- 集成测试：
- 配置一致性检查（含 `.env` / `account_dna.yaml`）：

## 合并信息
- 变更文件白名单：
- 冲突处理说明（如有）：
- 回滚方案：
