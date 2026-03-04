# 📘 Dashboard 交易功能说明（持久化版）

## 🎯 文档目标

这份文档用于说明 Dashboard 当前已实现的交易相关能力，重点覆盖：

- 🧠 TradingAgents 分析接入
- 📆 自动定投调仓（数据库持久化）
- 🚨 多重告警机制（数据库持久化）
- 📊 真实持仓接入链路（IBKR 实时 + DB 快照回退）

---

## 🧠 TradingAgents 分析（持仓页）

### 功能入口

- 页面：`services/dashboard/pages/2_持仓分析.py`
- 区块：`🧠 TradingAgents 分析`

### 用户可见能力

- 选择当前持仓标的后，点击“运行 AI 分析”触发多代理分析
- 展示结果：
  - 决策（BUY / SELL / HOLD）
  - 置信度（百分比 + 进度条）
  - 风险等级
  - 分析报告（全文）

### 调用链路

1. UI 触发 `analyzer.analyze(ticker, date)`
2. 分析器：`libs/tradingagents_adapter/analyzer.py`
3. 返回结构：`AnalysisResult`

### 异常处理

- 未安装 `tradingagents`：页面提示安装依赖
- 运行异常：页面错误提示，不阻塞其余图表

---

## 📊 真实持仓接入（替代模拟数据）

### 数据优先级

持仓页 `get_positions()` 已切换为以下优先链路：

1. **IBKR 实时持仓（首选）** ✅
2. **数据库快照回退**（`position_snapshots`）✅
3. **空数据兜底**（不再使用伪造持仓）✅

### 关键实现位置

- 页面：`services/dashboard/pages/2_持仓分析.py`
- 连接适配器：`libs/broker/ibkr_adapter.py`
- DB 快照读取：`libs/db/repo.py::latest_positions_snapshot`
- 配置读取：
  - `configs/account_dna.yaml`
  - `libs/settings.py`

### 配置来源规则

- host / port / account_id 优先取 `configs/account_dna.yaml`
- `client_id` 使用 `libs/settings.py`（环境变量）

### 页面稳定性处理

- 空持仓不会崩溃（已处理 `idxmax`、`selectbox`、图表）
- 盈亏百分比有除零保护

---

## 📆 自动定投调仓（DB 持久化）

### 功能入口

- 页面：`services/dashboard/pages/5_自动交易.py`
- 区块：`📆 自动定投调仓`

### 用户可见能力

- 创建定投计划（名称 / 标的 / 金额 / 频率 / 开始时间 / 最大执行次数）
- 查看计划列表（状态、已执行次数、总投入、下次执行）
- 查看“今日待执行计划”
- 点击“模拟执行”写入执行记录并更新计划统计

### 核心模块

- 计划引擎：`libs/rebalancer/auto_invest.py`
- 持久化接口：`libs/db/repo.py`
- 数据迁移：`infra/migrations/007_auto_invest_alerts.sql`

### DB 表设计

- `auto_invest_plans`
  - 计划主信息、执行统计、状态
- `auto_invest_executions`
  - 每次执行记录（金额、股数、价格、状态）

### 关键行为

- 启动时自动从 DB 加载计划
- 创建/暂停/恢复/取消/完成计划会实时落库
- 执行记录会落库并驱动计划统计更新

### 已修复边界问题

- 月频跨月（31 号 → 2 月）不再崩溃，按当月最后一天安全回退

---

## 🚨 多重告警机制（DB 持久化）

### 功能入口

- 页面：`services/dashboard/pages/5_自动交易.py`
- 区块：`🚨 多重告警机制`

### 用户可见能力

- 显示渠道状态：
  - 站内告警
  - 邮件告警
  - Webhook 告警
- 一键触发 3 类测试告警：
  - 大额交易告警
  - 单日亏损告警
  - 风控拒绝告警
- 展示最近告警列表（时间/级别/标题/内容）

### 核心模块

- 告警分发器：`libs/alerts/dispatcher.py`
- 导出入口：`libs/alerts/__init__.py`
- 持久化接口：`libs/db/repo.py`
- 数据迁移：`infra/migrations/007_auto_invest_alerts.sql`

### DB 表设计

- `alert_events`
  - 告警级别、标题、内容、触发渠道、时间

### 一致性修复

- 保存配置后会同步刷新 dispatcher 的渠道状态，避免“配置已改但运行态没变”

---

## 🧱 数据库迁移说明

### 新增迁移

- 文件：`infra/migrations/007_auto_invest_alerts.sql`
- 作用：创建自动定投与告警事件相关表

### 执行命令

```bash
python -m apps.console.migrate_db
```

---

## 📈 yfinance 前台设置

### 配置入口

- 页面：`services/dashboard/pages/4_系统设置.py`
- 区块：`📈 yfinance 配置`

### 可配置项

- `enabled`：是否启用 yfinance 数据源
- `default_benchmark`：默认 Beta 基准（SPY/QQQ/IWM/DIA）
- `lookback_days`：Beta 回看天数

### 配置落盘位置

- 文件：`configs/account_dna.yaml`
- 路径：`market_data.yfinance`

### 运行时读取

- `libs/settings.py` 暴露环境变量配置（`YFINANCE_*`）
- `libs/portfolio/beta_calculator.py` 读取 settings 决定是否启用与默认参数

---

## 🧪 验证建议

### 单元测试

```bash
pytest tests/unit/rebalancer/test_auto_invest.py -q
pytest tests/unit/test_alert_dispatcher.py -q
```

### 页面验证（手工）

1. 打开持仓页，确认可获取实时持仓或 DB 快照回退提示
2. 在自动交易页创建定投计划并执行模拟一次
3. 刷新页面后确认计划仍存在（DB 持久化生效）
4. 触发三类测试告警，检查“最近告警”列表是否更新

---

## 📌 当前限制与后续建议

- 当前定投执行按钮为“模拟执行”，真实下单仍需和执行引擎联动
- 告警当前为站内事件持久化，邮件/Webhook 实际发送能力可在后续接入
- 可进一步把持仓实时拉取结果按周期落库，减少页面冷启动等待
