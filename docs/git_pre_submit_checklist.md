# Git 提交前检查清单

本清单用于快速执行，不替代根目录 `AGENTS.md` 的正式规则。

## 使用场景
- 提交前 30 秒自检
- PR 创建前自检
- 合并冲突处理后复检

## 短版清单
- [ ] 本次变更不在 `main` 直接开发（使用 `feature/*` 或 `fix/*`）
- [ ] 未使用 `git rebase`，未对 `main` 执行 `push --force`
- [ ] 已执行 `git fetch origin` 并确认分叉状态
- [ ] 同步主线仅使用 `merge origin/main`（如需要）
- [ ] 未使用 `git add -A`，仅精确暂存目标文件
- [ ] 已执行 `git status --porcelain`
- [ ] 已执行 `git diff --name-only --cached`
- [ ] 子模块无 `-dirty`，或已隔离到单独分支处理
- [ ] stash 已命名，且未在 `main` 直接 `pop` 混合改动

## 最低命令集
```bash
git fetch origin
git rev-list --left-right --count origin/main...HEAD
git status --porcelain
git diff --name-only --cached
git stash list
```

## 规则来源
- 正式规则：`AGENTS.md`（第十四章：Git 协作与变更治理）
- PR 快速清单：`.github/pull_request_template.md`
