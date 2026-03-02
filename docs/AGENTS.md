# Docs 目录指南

`docs/` 是知识沉淀层，不是契约源；契约以 OpenSpec/spec 为准。

## 哪里看
- 文档索引：`docs/README.md`
- 入门背景：`docs/project_onboarding_context.md`
- 摄入语义：`docs/ingest.md`
- 新人指引：`docs/onboarding.md`

## 怎么做
- 只写“指向性摘要 + 路径引用”，避免复制契约正文。
- 优先按主题拆分文档，避免把所有内容堆入单文件。
- 若涉及接口/数据规则，必须引用对应 spec 或代码权威位置。

## 禁止做什么
- 不要让 docs 与 `openspec/spec` 出现冲突描述。
- 不要在 `docs/` 写成第二份契约（重复维护会漂移）。
- 不要多个并线任务同时改同一 docs 文件。

## 常用命令
```bash
# 文档变更后，至少补充引用路径并核对契约一致性
```
