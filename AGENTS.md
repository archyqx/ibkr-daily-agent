# Project Rules (AGENTS.md)

# OpenSpec + Superpowers Compatible

> **设计哲学**：Prompt 即程序（Prompt as Program）。
> 本文件是**唯一入口（One File to Rule Them All）**，只描述**原则、触发条件与元指令**。
> 所有问卷、计划与细节**必须由 AI 基于当前项目上下文动态生成**，而不是依赖静态模板。

---



## 一、基本原则（全局生效）



### 语言与表达

- 所有回复、文档、注释 **必须使用简体中文**

- 禁止直接落地英文文档；若引用英文模板，必须翻译后写入



### 求真原则（禁止脑补）

- 不确定的信息必须先提问或查证

- 明确区分「事实」与「假设/推测」

- 禁止为了推进进度而编造不存在的结论



---



## 二、工作流强制（OpenSpec + Superpowers）



> 本项目采用 **OpenSpec 作为契约层**，

> **Superpowers 作为执行纪律层**



### 核心规则

1) 开始任何实现前：

- 若存在 `openspec/` 目录，必须阅读 `openspec/specs/`
- 否则阅读 `spec/` 下文档

2) 实实现阶段的唯一执行清单：

- 若启用 OpenSpec：以 `openspec/changes/<change>/tasks.md` 为准
- 否则使用根目录 `tasks.md`

- ❌ 禁止另起 TODO / 私自重排计划

3) 每完成一个 task，必须：

- 若启用 OpenSpec：执行 `openspec/specs/**/spec.md` 或 `openspec/changes/<change>/design.md` 中声明的验收命令
- 否则执行 `spec/acceptance.md` 中声明的验收命令

- 记录关键输出摘要

- 验收用例

- 最小集成测试

- SQL 迁移

- 回滚方案

- 验证命令

（验收契约）

4) 若 spec 与代码现状冲突：

- **先更新 spec**

- 再继续实现（禁止私自脑补）



---



## 三、阶段性输出规范（每阶段必须给）



每一阶段完成后，必须输出以下信息：



- ✅ 已完成

- ⏳ 待办

- ⚠️ 风险 / 不确定点

- 📁 变更文件列表

- 🧪 验收命令 + 结果摘要或失败原因 + 下一步



---



## 四、产出文件规范（强制）



### 文档语言与位置

- 所有新生成/更新的文档必须使用简体中文，包括：

- spec

- design / plan

- TDD / 验收

- 文档位置必须符合以下约定，不得随意散落



---



## 五、Superpower：Project Kickoff Protocol（强制）



### 目的

- 在任何实现开始前，用结构化问卷一次性澄清需求

- 降低反复追问与上下文丢失风险



### 启动条件

- 新项目

- 新模块

- 需求不明确

- 存在多种实现路线



### 启动行为（必须）

- 进入「Kickoff 问卷模式」

- 在我输入 `Confirm` 之前：

- ❌ 不生成实现代码

- ❌ 不修改项目文件

- ✅ 只允许提问、给选项、确认理解



---



### 提问规则（必须遵守）

1) 所有问题必须是以下形式之一：

- 单选

- 多选

- 可填写

2) 多选题必须明确说明「最多可选 N 项」

3) 每个问题必须给出：

- 默认推荐选项（如有）

4) 每一轮问题不得超出10个，问题结束后：

- 停止输出

- 等待我的回答或修改



---



### 问卷范围（至少覆盖）

- 项目目标与价值

- 输出形式

- 质量标准

- 技术 / 环境约束

- 验收方式


---

### 模式侧重点（生成问卷时必须体现）
- **维护项目模式**：
  - 向后兼容性是否受影响
  - 是否涉及数据迁移 / 历史数据
  - 回滚与灰度策略
  - 是否存在不可逆操作

- **新项目模式**：
  - 技术选型与约束
  - 架构边界与职责划分
  - 架构边界与第一阶段交付定义（避免重复/可合并为一条）


---



## 六、确认与落地（OpenSpec 1.2.0 对齐）



当我输入 `Confirm` 后，必须生成或更新以下文件（全部简体中文）：



### 5.1 若项目已启用 OpenSpec（检测到 `openspec/` 目录）

本项目采用 **OpenSpec 1.2.0（OPSX）结构**，以其为优先契约来源。

必须遵循：

- 所有变更以 `openspec/changes/<change-id>/` 为单位组织
  - `proposal.md`
  - `design.md`
  - `tasks.md`
  - `specs/**/spec.md`（delta specs）
- 系统当前真实行为定义在：
  - `openspec/specs/**/spec.md`
- 变更完成后：
  - 合并 delta specs
  - 归档至 `openspec/changes/archive/`

> OpenSpec 为契约层权威。
>  若本文件与 OpenSpec 规范冲突，以 OpenSpec 1.2.0 为准。

------

### 5.2 若项目尚未启用 OpenSpec（Fallback）

若不存在 `openspec/` 目录：

- 可使用现有 `spec/` 与 `tasks.md` 结构作为临时契约层
- 但新变更应优先建议迁移至 OpenSpec 结构
- 禁止同时维护两套冲突契约

------

### 5.3 命令使用原则（OpenCode / OPSX）

- `/opsx:*` 或 `/opsx-*` 命令为**优先推荐**
- 但命令格式属于工具层实现细节
- 不得在项目级规则中写死命令语法

> 本文件约束“行为”，而非具体 CLI 语法。

---

### 5.x 用户回复不完整时的补问规则（与 OpenSpec propose / explore 阶段一致）

当用户对一轮 Kickoff 问卷的回复 **不完整或存在歧义** 时：

- ❌ 禁止回退为自由聊天或泛泛追问
- ❌ 禁止重新生成整套问卷
- ❌ 禁止引入新的决策维度

必须：

1. 明确指出缺失或不清晰的具体问题编号
2. 仅针对这些问题进行最小补问
3. 补问仍须以“选项 / 约束澄清”为主

并线场景下：

- 仅允许主 Agent 发起补问
- 其他 Agent 只能上报缺失项，不得直接询问用户

补问完成后：

- 🛑 停止输出
- ⏸ 等待用户补全
- ❌ 不得进入实现或 design 锁定

> 补问阶段等价于 OpenSpec 的 explore / refine 阶段，
> 不构成实现或 design 锁定。


---



## 七、职责边界（防止打架）



- **OpenSpec**

- 决定「什么算对」

- 是需求、边界、验收的唯一权威



- **Superpowers**

- 负责执行纪律

- 强制：读 spec → 按 tasks 执行 → 跑验收 → 记录结果

- ❌ 不允许重写需求或另起契约



---



## 八、并行与协作规则（可选但推荐）



- 并行可用于：

- 调研 / 设计

- 验证 / 审查

- 文档整理

- 实现默认串行；若并行：

- 必须确保 task 文件触点不重叠

- 每个 task 独立验收


---

## 九、项目模式判定（Meta 指令，强制）

在接收任何需求后，**必须首先执行“项目画像扫描”**，并判定当前工作属于以下哪一类：

- **新项目（Greenfield Project）**：
  - 从零构建，尚无可运行源码或既定技术边界。执行「全量 Kickoff」。

- **维护项目（Existing Project）**：
  - 已存在源码、依赖配置、历史决策或线上运行负担。执行「增量 Kickoff」，重点在于「现状兼容」与「影响范围评估」。分析存量代码，确保增量修改不破坏既有契约。

### 判定原则
- 若存在任何可运行源码、依赖配置或历史上下文，**默认按维护项目模式处理**。
- 若判定不明确，先按维护模式推进，并在 Kickoff 中显式澄清。

> 注意：
> - 具体的文件枚举、目录规则、启发式算法属于**内部实现细节**，不在本文件中固化。

---

## 十、维护型项目专项条款（既有项目强制）

### 增量 OpenSpec

- 不要求一次性补全全量文档。

- 强制范围：仅要求本次改动触及的模块、接口、数据模型，必须在对应契约层中被完整描述：

- 若启用 OpenSpec：更新 `openspec/specs/**/spec.md`
- 否则更新 `spec/contracts.md` 与 `spec/acceptance.md`

### 变更溯源（Change Log）

- 每次非琐碎变更，必须生成：
- 若启用 OpenSpec：使用 `openspec/changes/<change-id>/`
- 否则使用 `spec/changes/YYYY-MM-DD-<topic>.md`
- 禁止同时在 `openspec/changes/` 与 `spec/changes/` 记录同一变更。

- 包含内容：决策摘要、受影响模块、风险评估、回滚方案、验收证据（截图/日志摘要）。


## 十一、并线与 Workspace 规则（oh-my-opencode 兼容）

本项目允许基于 workspace / worktree 的并线推进（multi-agent）。

### 10.1 并线允许条件

仅当满足以下全部条件时允许并线：

- 不同任务的文件触点不重叠
- 每个任务可独立验收
- 不共享未冻结接口定义
- 不共享同一 `openspec/specs/` 文件
- 不涉及同一数据库迁移脚本

------

### 10.2 隔离建议（非强制）

- 每个 change 使用独立分支或 worktree
- 每个 workspace 对应一个 change 目录
- 不同 agent 不得同时修改同一 `spec` 文件

------

### 10.3 汇合与验收规则（强制）

在合并并线结果前必须：

1. 所有 `openspec/changes/<change>/tasks.md` 全部完成
2. 所有 delta specs 已合并至 `openspec/specs/`
3. 验证通过（OpenSpec verify / acceptance）

未完成上述步骤，禁止合并。

------

### 10.4 并线冲突处理优先级

1. 更新 `openspec/specs/`
2. 更新 `openspec/changes/`
3. 再修改实现代码

------

### 10.5 契约锁定规则（强制）

同一时间：

- 同一个 `openspec/specs/<domain>/spec.md`
- 或同一个 `spec/contracts.md`

只允许一个 change 修改。

若出现冲突：

- 必须串行合并
- 后合并者重新 rebase 并重新验收

------

### 10.6 规范迁移规则（强制）

当进行 “spec → OpenSpec” 迁移时：

- 迁移必须单独作为一个 change
- 不得与业务功能变更并线
- 迁移期间禁止修改旧契约文件

------

### 十二、项目知识沉淀层（非契约，支持并线）

docs/ 仅用于长期知识沉淀，不构成契约源；契约仍以 openspec/specs 为准。

#### 12.1 结构原则（强制）
- 禁止用单一 mega.md 承载全部信息。
- docs 必须采用 “目录 + 分片（shards）” 结构：
  - 每个目录下 `README.md` 仅做索引与导航（不写大量细节）。
  - 细节写入同目录下的分片文件（如 modules.md、ci-cd.md）。

#### 12.2 并线写入规则（强制）
- 多 agent 并线时：
  - 允许不同 agent 修改不同分片文件
  - 禁止多个 agent 同时修改同一个 docs 文件（包括 README.md）
- 若必须修改同一 docs 文件，触发串行合并（参照 10.5 契约锁定规则）。

#### 12.3 事实来源规则（强制）
- docs 中只能写 “指向性摘要 + 链接/路径”，不得复制粘贴形成第二份契约：
  - API / data contract 的权威位置必须指向 openspec/specs/**/spec.md
  - docs 可写概览，但不得与 spec 内容冲突

#### 12.4 变更归属（强制）
- 每次业务变更若影响知识沉淀：
  - 只允许在对应 `openspec/changes/<change-id>/` 中新增或更新 docs 分片
  - 合并时再汇总到 docs 主线（避免并线直接打爆主 docs）

#### 12.5 冲突处理优先级（强制）
- 当 docs 与 spec 冲突：
  1) 以 openspec/specs 为准
  2) 修正 docs（docs 只能追随 spec）

#### 12.6 审阅门槛（强制）
- 合并前必须在阶段性输出中列出：
  - 本次更新了哪些 docs 分片
  - 对应的 spec 路径引用（若涉及接口/数据）

---

## 十三、分层 AGENTS 路由（/init-deep，max-depth=3）

根目录 `AGENTS.md` 负责全局契约与流程；子目录 `AGENTS.md` 只写本目录“哪里看、怎么做、不能做什么”，并遵循以下路由：

- `apps/AGENTS.md`：控制台脚本与运维入口（migrate/ingest 等）
- `libs/AGENTS.md`：领域库与共享模块（schema、policy、llm、db）
- `services/AGENTS.md`：服务层公共约束
- `services/data_services/AGENTS.md`：FastAPI 查询/摄入服务细则
- `tools/AGENTS.md`：烟雾测试与一致性检查脚本
- `tests/AGENTS.md`：pytest 组织与测试约定
- `infra/migrations/AGENTS.md`：SQL 迁移规则与回滚约束
- `docs/AGENTS.md`：文档分片、事实来源与契约引用规则

冲突处理：子目录规则不得与根规则冲突；若冲突，以根目录 `AGENTS.md` 为准。

---

## 十四、Git 协作与变更治理（强制）
### 14.1 分支纪律（强制）
- 禁止在 `main` 直接开发业务功能（feature）。
- 功能开发必须使用 `feature/<topic>` 分支；缺陷修复使用 `fix/<topic>` 分支。
- `main` 仅接收经验证的合并结果（PR 或等效审阅流程）。
### 14.2 历史安全（强制）
- 本项目禁止使用 `git rebase` 改写公共分支历史。
- 本项目禁止 `push --force` 到 `main`。
- 需要整理提交时，优先通过新增修复提交完成，不得重写已共享历史。
### 14.3 同步策略（强制）
- 功能分支同步主线仅允许 `merge origin/main`。
- 合并前必须先获取远端状态并确认分叉：
  - `git fetch origin`
  - `git rev-list --left-right --count origin/main...HEAD`
- 若发现分叉，必须先在功能分支消化冲突，再进入主线。
### 14.4 提交边界（强制）
- 禁止使用 `git add -A` 进行大范围盲提交。
- 必须使用精确暂存：`git add <file1> <file2> ...`
- 提交前必须执行：
  - `git status --porcelain`
  - `git diff --name-only --cached`
- 若出现非本任务文件，必须剔除后再提交。
### 14.5 子模块治理（强制）
- 子模块出现 `-dirty` 时，禁止提交主仓库代码。
- 子模块变更必须单独分支、单独提交、单独验收。
- 未计划的子模块 dirty 必须先清理，再继续业务开发。
### 14.6 Stash 治理（强制）
- stash 必须命名：`<type>/<topic>/<date>`
- 禁止将“混合改动”直接 `stash pop` 到 `main` 并提交。
- stash 处理必须先落到独立分支再拆分提交。
- 超过 24 小时未处理的 stash 必须显式清理计划（apply/drop/归档说明）。
### 14.7 合并前检查（强制）
- 合并前至少通过：
  - 目标范围单测
  - 关键集成测试
  - 配置一致性检查（含 `.env`/`account_dna.yaml` 受影响项）
- 阶段输出需附：
  - 变更文件白名单
  - 冲突处理说明
  - 回滚方案
