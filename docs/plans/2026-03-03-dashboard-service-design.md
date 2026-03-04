# Streamlit Dashboard 服务设计（维护项目增量）

## 背景与目标
- 在现有 `services/` 体系中新增 `services/dashboard/`，提供可直接运行的 Streamlit 多页面控制台。
- 覆盖账户配置、持仓分析、定期分析、系统设置四类页面，满足 MVP 可演示与后续联调需求。
- 与既有后端契约保持一致：数据查询优先对接 `services/data_services/app/routes.py`，失败时允许展示降级提示与本地模拟数据。

## 约束与假设（显式）
- 事实：当前仓库仅已有 `services/data_services/`，未存在 `services/dashboard/`。
- 事实：项目契约主文件为 `SPEC.md`，要求可运行与可测试。
- 假设（因用户未补充答复，采用默认推荐）：
  - 配置持久化采用“API 为主 + 本地 YAML 回退”。
  - 数据来源采用“真实接口 + 本地模拟双模式”。

## 方案对比（2-3 种）

### 方案 A：前端独立、仅本地 YAML + 模拟数据
- 优点：开发速度最快，依赖最少。
- 缺点：与真实服务脱节，联调时重构成本高。

### 方案 B（推荐）：API 优先 + 本地回退，双数据模式
- 优点：兼顾可演示性与可联调性；后端暂不可用时页面仍可工作。
- 缺点：需要额外封装错误处理与回退逻辑。

### 方案 C：强依赖后端 API，不提供回退
- 优点：行为最统一，线上一致性最好。
- 缺点：本地/CI 环境易受后端可用性影响，迭代阻塞风险高。

推荐采用方案 B。

## 架构设计

### 目录结构
- 新增：`services/dashboard/app.py`（主入口）
- 新增：`services/dashboard/pages/` 四个页面
- 新增：`services/dashboard/components/`（图表、表单、认证）
- 新增：`services/dashboard/utils/`（API 调用、配置管理）
- 新增：`services/dashboard/requirements.txt`
- 新增：`services/dashboard/Dockerfile`

### 模块职责
- `app.py`：全局页面配置、品牌头部、侧栏快速概览（账户摘要卡片）。
- `pages/1_账户配置.py`：IBKR Gateway 参数、Paper/Live 切换、连接测试、配置保存。
- `pages/2_持仓分析.py`：持仓表格与 4 类 Plotly 图表（净值线、分布饼图、盈亏柱状、行业分布）。
- `pages/3_定期分析.py`：频率、邮件推送、分析类型、任务列表管理。
- `pages/4_系统设置.py`：LLM Provider、API Key、Proxy 端点、模型选择。
- `components/charts.py`：通用图表构造函数，统一样式与暗色主题适配。
- `components/forms.py`：通用表单组件（账户配置、系统设置等）。
- `components/auth.py`：GitHub OAuth 授权按钮与 session 状态检查。
- `utils/api.py`：请求 `data_services` API，统一超时、异常、错误提示。
- `utils/config.py`：YAML 读写与默认值管理，支持 API 失败回退。

### 数据流
1. 页面触发查询/保存动作。
2. `utils/api.py` 先请求后端 API。
3. 失败时返回结构化错误，页面可切换到模拟数据或读取本地 YAML。
4. UI 层统一使用中文提示，且保留“数据来源（真实/模拟）”标识。

### 错误处理
- 网络错误：显示 `st.error`，同时给出重试按钮。
- 空数据：显示 `st.info` 与空状态占位图。
- 配置写入失败：提示失败原因，不清空用户输入。
- OAuth 未配置：给出 `st.warning`，不阻断主功能。

### 主题与体验
- 默认兼容 Streamlit 暗色主题。
- 图表模板优先 `plotly_dark`（暗色）并在亮色主题下自动回退 `plotly_white`。
- 所有文案保持简体中文。

## 验收与验证
- 启动：`streamlit run services/dashboard/app.py` 可正常加载多页面。
- 语法：`python -m compileall services/dashboard` 通过。
- LSP：对新增 Python 文件运行 diagnostics，确保无 error。
- 手工验收：
  - 账户配置页面可保存并读取配置。
  - 持仓分析页面在真实/模拟数据下均可渲染图表。
  - 定期分析与系统设置页面可增删/保存配置。

## 引用路径（权威来源）
- 项目目标与约束：`SPEC.md`
- 服务层约束：`services/AGENTS.md`
- 已有 API 行为：`services/data_services/app/routes.py`
