# 🚀 IBKR Daily Agent 零基础入门指南（从 0 到可用）

> 适用对象：第一次接触本系统、完全不了解代码结构的同学。  
> 目标：你按本指南一步步执行，最终能看到 Dashboard、看到真实/回退持仓、能创建定投计划并触发告警。

---

## 0️⃣ 你会得到什么

完成后你将具备：

1. ✅ 本地基础服务（Postgres / Redis / data_services 等）
2. ✅ Dashboard 可访问（账户配置 / 持仓分析 / 自动交易 / 系统设置）
3. ✅ 真实持仓链路（IBKR 实时优先，数据库快照回退）
4. ✅ 自动定投调仓（已持久化到数据库）
5. ✅ 多重告警机制（已持久化到数据库）

---

## 1️⃣ 启动前准备（必须先做）

### 1.1 安装依赖

- Docker + Docker Compose
- Python 3.11+
- uv（项目使用 uv 执行 Python 依赖与命令）

### 1.2 复制环境变量

在项目根目录执行：

```bash
cp .env.example .env
```

### 1.3 必改配置（`.env`）

至少确认这些键：

- `POSTGRES_HOST/PORT/DB/USER/PASSWORD`
- `IBKR_GATEWAY_HOST`
- `IBKR_GATEWAY_PORT`
- `IBKR_CLIENT_ID`
- `IBKR_ACCOUNT_ID`
- `YFINANCE_ENABLED`
- `YFINANCE_DEFAULT_BENCHMARK`
- `YFINANCE_LOOKBACK_DAYS`

> 建议先用 paper 账户验证，确认稳定后再切 live。

---

## 2️⃣ 一键启动（基础服务）

### 2.1 启动容器服务

```bash
make up
```

### 2.2 执行数据库迁移

```bash
source .venv/bin/activate
python -m apps.console.migrate_db
```

### 2.3 健康检查

```bash
curl http://localhost:8001/health
curl http://localhost:8001/healthz
curl http://localhost:8001/metrics
```

预期：`/health` 与 `/healthz` 返回可用状态。

---

## 3️⃣ 启动 Dashboard（前台）

在项目根目录执行：

```bash
source .venv/bin/activate
streamlit run services/dashboard/app.py --server.port 8501
```

浏览器打开：

- `http://localhost:8501`

---

## 4️⃣ 首次使用建议顺序（非常重要）

下面是推荐的“首日任务顺序”，按这个做不容易踩坑。

### Step A：先做账户预设（页面：⚙️ 账户配置）

你需要配置：

- 账户 ID（`account.id`）
- IBKR Gateway Host / Port
- Paper 模式开关

点击“测试连接”，确认可连通后再做后续页面操作。

### Step B：再做系统预设（页面：🔧 系统设置）

你需要配置：

- LLM Provider（可选）
- TradingAgents 开关
- 📈 yfinance 配置（enabled / benchmark / lookback）

点击“保存所有设置”，配置会落到：`configs/account_dna.yaml`。

### Step C：查看持仓（页面：📊 持仓分析）

系统数据优先级：

1. IBKR 实时持仓
2. 数据库快照回退
3. 空数据兜底

你可以在这里：

- 看总市值与盈亏
- 看持仓分布图
- 运行 🧠 TradingAgents 分析

### Step D：启用自动交易能力（页面：🤖 自动交易控制）

你可以在这里：

- 打开自动交易总开关
- 设置交易次数/金额限额
- 创建自动定投计划
- 查看今日待执行计划
- 触发告警测试（大额交易/单日亏损/风控拒绝）

---

## 5️⃣ 关键数据看哪里

### 5.1 配置文件

- 账户与策略配置：`configs/account_dna.yaml`
- 环境配置：`.env`

### 5.2 数据库表（本期重点）

- 定投计划：`auto_invest_plans`
- 定投执行记录：`auto_invest_executions`
- 告警事件：`alert_events`
- 持仓快照：`position_snapshots`

### 5.3 关键功能代码位置

- 真实 IBKR 适配器：`libs/broker/ibkr_adapter.py`
- 自动定投引擎：`libs/rebalancer/auto_invest.py`
- 告警分发器：`libs/alerts/dispatcher.py`
- 持仓页面：`services/dashboard/pages/2_持仓分析.py`
- 自动交易页面：`services/dashboard/pages/5_自动交易.py`

---

## 6️⃣ MCP 在当前项目里的作用（你问的重点）

当前项目代码链路是：

- Dashboard / 服务层 → `IBKRAdapter`（`ib_async`）→ IBKR Gateway/TWS

也就是说：**目前没有“IBKR MCP 中间层”在业务代码内落地调用**。  
你看到的 MCP，主要是开发/运维时的工具层能力（例如在开发会话里辅助查询、执行、自动化），不是系统运行时的交易数据中台。

---

## 7️⃣ 常见问题排查

### Q1：持仓页没数据

先检查：

1. 账户配置页是否连接成功
2. IBKR Gateway/TWS 是否在运行
3. DB 是否有 `position_snapshots` 快照可回退

### Q2：定投计划刷新后丢失

现在已做 DB 持久化。若丢失，通常是：

- 数据库连接不可用
- 迁移未执行（缺表）

先跑一次：

```bash
python -m apps.console.migrate_db
```

### Q3：告警按钮点了没记录

检查：

- 自动交易页“多重告警机制”列表是否有新增
- DB `alert_events` 表是否有新增

---

## 8️⃣ 每日标准操作（建议）

每天按这个节奏：

1. 启动服务（`make up`）
2. 打开 Dashboard
3. 账户连接检查
4. 看持仓分析 + 跑 TradingAgents
5. 查看定投待执行与告警
6. 收盘后看报告/日志

---

## 9️⃣ 关闭系统

```bash
make down
```

Dashboard 前台进程用 `Ctrl+C` 结束。
