# IBKR Daily Agent

> 🚀 面向个人投资者的智能交易助手，集成 IBKR、AI 分析与自动化策略

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-compose-blue.svg)](docker-compose.yml)

> 📚 **一键跳转文档中心**
>
> - 🚀 上手指南：[`docs/quickstart.md`](docs/quickstart.md)
> - 🧩 功能说明：[`docs/features.md`](docs/features.md)
> - 🛠 运维指南：[`docs/operations.md`](docs/operations.md)
> - 🏗 架构设计：[`docs/architecture.md`](docs/architecture.md)
> - 🔌 组件集成：[`docs/integrations.md`](docs/integrations.md)
> - 🗂 文档索引：[`docs/README.md`](docs/README.md)

---

## 📖 目录

- [小白用户快速开始](#-小白用户快速开始) - 不懂代码也能用
- [全栈开发者指南](#-全栈开发者指南) - 完整搭建与扩展
- [功能特性](#-功能特性) - 我们能做什么
- [架构设计](#-架构设计) - 技术实现细节
- [常见问题](#-常见问题) - Troubleshooting

---

## 👶 小白用户快速开始

### 什么是 IBKR Daily Agent？

这是一个**帮你管理 Interactive Brokers (盈透证券) 账户**的智能工具：
- 📊 **实时看持仓** - 盈亏一目了然
- 🤖 **AI 分析建议** - TradingAgents 多维度分析
- 📅 **自动定投** - 定期定额投资无需手动
- ⚠️ **风控提醒** - 超出预设规则自动告警
- 📈 **定期报告** - 每日/每周自动生成投资分析

### 5分钟启动（不需要写代码）

#### 1️⃣ 安装依赖软件

| 软件 | 用途 | 下载链接 |
|------|------|---------|
| Docker Desktop | 运行数据库和服务 | [官网下载](https://www.docker.com/products/docker-desktop/) |
| IB Gateway 或 TWS | 连接你的 IBKR 账户 | [IBKR 下载](https://www.interactivebrokers.com/en/index.php?f=16457) |

#### 2️⃣ 一键启动

```bash
# 下载项目
git clone https://github.com/archyqx/ibkr-daily-agent.git
cd ibkr-daily-agent

# 复制配置模板
cp .env.example .env

# 启动所有服务（数据库 + Dashboard）
docker compose -f docker-compose-data.yml up -d

# 等待30秒初始化...
sleep 30

# 运行数据库迁移
python -m apps.console.migrate_db
```

#### 3️⃣ 打开浏览器访问

```
http://localhost:8501
```

你会看到：
- 📊 **持仓分析** - 当前持仓和盈亏
- ⚙️ **账户配置** - 连接 IBKR
- 🤖 **自动交易** - 定投计划和风控设置

#### 4️⃣ 连接你的 IBKR 账户

1. **启动 IB Gateway**（推荐）或 TWS
   - 登录你的 Paper Trading（模拟盘）账户
   - Edit → Global Configuration → API → Settings
   - ✅ Enable "ActiveX and Socket Clients"
   - 🔢 Socket port: `4002`

2. **在 Dashboard 测试连接**
   - 进入页面：`⚙️ 账户配置`
   - 点击按钮：`🔄 测试连接`
   - 看到 `✅ 连接成功` 即可！

#### 5️⃣ 体验核心功能

| 功能 | 操作路径 | 效果 |
|------|---------|------|
| 查看持仓 | `📊 持仓分析` | 实时显示盈亏、行业分布 |
| AI 分析 | 持仓页底部选择标的 → `运行 AI 分析` | 得到 Buy/Sell/Hold 建议 |
| 设置定投 | `🤖 自动交易` → `📆 自动定投调仓` | 每周自动买入指定标的 |
| **删除定投计划** | `🤖 自动交易` → 点击计划右侧 `🗑️ 删除` | 安全删除计划（运行中需多次确认） |
| **交易前审核** | `🔍 交易前审核` | 预检查 + DNA 合规 + TA 分析三重验证 |
| **周频调仓** | 命令行执行 `python -m apps.console.run_rebalance --live` | 基于 MA200+ 回撤的自动调仓 |
| 定期报告 | `📅 定期分析` | 每日9点自动生成市场分析 |

---

## 🛠️ 全栈开发者指南

### 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| **前端** | Streamlit | 1.28+ |
| **后端 API** | FastAPI | 0.100+ |
| **数据库** | PostgreSQL | 14+ |
| **缓存** | Redis | 7+ |
| **IBKR 连接** | ib_async | 2.1+ |
| **AI 分析** | TradingAgents | GitHub 最新 |
| **数据** | OpenBB Platform | 4.x |
| **部署** | Docker Compose | 2.20+ |

### 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         用户层 (User Layer)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │   Streamlit  │  │   CLI Tools  │  │   Scheduled Jobs     │  │
│  │   Dashboard  │  │   (控制台)    │  │   (定时任务)          │  │
│  │   Port 8501  │  │              │  │                      │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────┬───────────┘  │
└─────────┼─────────────────┼─────────────────────┼──────────────┘
          │                 │                     │
          └─────────────────┼─────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                        服务层 (Service Layer)                    │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              FastAPI Data Services (Port 8001)          │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │   │
│  │  │ Ingest API  │  │ Query API   │  │ Task Management │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────────┘  │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                       领域层 (Domain Layer)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ libs/broker/ │  │ libs/policy/ │  │ libs/rebalancer/     │  │
│  │ IBKRAdapter  │  │ Gates/Rules  │  │ AutoInvest/Executor  │  │
│  └──────┬───────┘  └──────────────┘  └──────────────────────┘  │
│         │                                                       │
│  ┌──────┴───────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ libs/schemas/│  │ libs/db/     │  │ libs/task_tracker/   │  │
│  │ Data Models  │  │ Repository   │  │ Redis Store          │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      基础设施层 (Infra Layer)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ PostgreSQL   │  │ Redis        │  │ IBKR Gateway/TWS     │  │
│  │ Port 5432    │  │ Port 6379    │  │ Port 4002            │  │
│  │ - Positions  │  │ - Task Queue │  │ - Real-time Quotes   │  │
│  │ - Orders     │  │ - Cache      │  │ - Order Execution    │  │
│  │ - Alerts     │  │ - Session    │  │ - Account Data       │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ External APIs                                            │  │
│  │ - OpenBB (Market Data)                                   │  │
│  │ - TradingAgents (AI Analysis)                            │  │
│  │ - FRED (Macro Economic)                                  │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 核心链路详解

#### 1. IBKR 数据流（持仓获取）

```
Dashboard (持仓分析页)
    │
    ├──► IBKRAdapter.connect() ──► ib_async.IB.connect()
    │                                    │
    │                                    ▼
    │                              IBKR Gateway/TWS (Socket API)
    │                                    │
    │                                    ▼
    │                              fetch_positions_snapshot()
    │                                    │
    ▼                                    ▼
持仓展示 ◄── OpenBB 刷新价格 ◄── 返回 Position[]
```

**关键代码位置**：
- `services/dashboard/pages/2_持仓分析.py:60` - Dashboard 调用
- `libs/broker/ibkr_adapter.py:71-82` - Adapter 连接
- `libs/broker/ibkr_adapter.py:101-138` - 获取持仓

#### 2. 订单执行流（DNA 合规检查）

```
交易请求
    │
    ├──► DNAComplianceService.check_order()
    │         │
    │         ├──► run_pretrade_gate() ──► 检查约束条件
    │         │                              - max_single_position_pct
    │         │                              - max_gross/net_exposure_pct
    │         │                              - risk_mode
    │         │
    │         └──► _check_account_type_rules()
    │                    - 长线/短线操作权限
    │                    - Beta 限制
    │
    ▼
合规结果: PASS / REVIEW / BLOCK
    │
    ├──► PASS ──► 提交到 IBKR
    │
    └──► BLOCK ──► 拒绝并记录原因
```

**关键代码位置**：
- `libs/execution/dna_compliance.py:65-140` - 合规检查主逻辑
- `libs/policy/gates.py:103-138` - 预交易门控

### 本地开发环境搭建

#### 方式一：Docker Compose（推荐）

```bash
# 1. 克隆仓库
git clone https://github.com/archyqx/ibkr-daily-agent.git
cd ibkr-daily-agent

# 2. 配置环境
cp .env.example .env
# 编辑 .env，填入你的 API Keys

# 3. 启动基础设施
docker compose -f docker-compose-data.yml up -d

# 4. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 5. 安装依赖
pip install -r requirements.txt

# 6. 运行迁移
python -m apps.console.migrate_db

# 7. 启动服务
# Terminal 1: Data Services
uvicorn services.data_services.app.main:app --host 0.0.0.0 --port 8001

# Terminal 2: Dashboard
streamlit run services/dashboard/app.py --server.port=8501
```

#### 方式二：纯本地（无 Docker）

需要手动安装：
- PostgreSQL 14+
- Redis 7+
- Python 3.11+

```bash
# 安装依赖后，修改 .env 指向本地服务
POSTGRES_HOST=localhost
REDIS_HOST=localhost
```

### 项目结构

```
ibkr-daily-agent/
├── apps/                          # 可独立运行的应用
│   ├── console/                   # CLI 工具（迁移、健康检查）
│   └── scheduler/                 # 定时任务执行器
│
├── configs/                       # 配置文件
│   ├── account_dna.yaml          # 账户DNA、风控规则
│   └── llm_providers.yaml        # LLM provider 配置
│
├── docs/                          # 文档
│   ├── features.md               # 功能详细说明
│   ├── operations.md             # 运维指南
│   ├── quickstart.md             # 快速上手
│   └── architecture.md           # 架构设计（本文档）
│
├── infra/                         # 基础设施
│   └── migrations/               # 数据库迁移脚本
│
├── libs/                          # 核心业务库
│   ├── account/                  # 账户类型映射
│   ├── broker/                   # IBKR 适配器 (ib_async)
│   ├── data_services_domain/     # 数据服务领域
│   ├── db/                       # 数据库仓储
│   ├── execution/                # 交易执行、合规检查
│   ├── policy/                   # 策略与门控
│   ├── rebalancer/               # 再平衡、定投
│   ├── schemas/                  # 数据模型定义
│   ├── settings.py               # 配置读取
│   └── task_tracker/             # Redis 任务追踪
│
├── services/                      # 对外服务
│   ├── dashboard/                # Streamlit 前端
│   │   ├── app.py               # 入口
│   │   └── pages/               # 各功能页面
│   └── data_services/            # FastAPI 后端
│       └── app/
│           ├── main.py          # FastAPI 入口
│           └── routes.py        # API 路由
│
├── tests/                         # 测试
│   ├── unit/
│   └── integration/
│
├── docker-compose-data.yml       # 数据层服务
├── docker-compose.yml            # 应用服务
├── Makefile                      # 常用命令
├── requirements.txt              # Python 依赖
└── README.md                     # 本文件
```

### 扩展开发指南

#### 添加新的数据源

```python
# libs/data_services_domain/your_adapter.py
from libs.schemas.ingest import PriceTick

class YourDataAdapter:
    def get_historical_price(self, symbol: str, start_date: str) -> list[PriceTick]:
        # 实现获取逻辑
        pass
```

#### 添加新的风控规则

```python
# libs/policy/gates.py

def your_custom_checker(policy: Policy, proposal: TradeProposal) -> Optional[str]:
    """返回 None 表示通过，否则返回违规原因。"""
    if some_condition:
        return "violation reason"
    return None

# 在 run_pretrade_gate() 中添加检查
checks["your_custom_checker"] = your_custom_checker(policy, proposal)
```

---

## ✨ 功能特性

### 已实现

- [x] **IBKR 实时持仓** - 通过 ib_async 连接 TWS/Gateway
- [x] **OpenBB 行情数据** - 主数据源，支持 yfinance/tiingo 等
- [x] **TradingAgents AI 分析** - 多代理协作生成交易建议
- [x] **自动定投计划** - 日/周/月频，支持智能定投策略
- [x] **DNA 合规检查** - 交易前自动风控验证
- [x] **Redis 任务追踪** - 实时查询分析任务状态
- [x] **定期分析报告** - Cron 表达式调度，邮件推送
- [x] **多账户视图** - 长线/短线/总账户联动

### 规划中

- [ ] 交易后审计报告自动生成
- [ ] 宏观数据驱动仓位调整
- [ ] 移动端 PWA 支持
- [ ] 多语言国际化

---

## 📚 外部组件官方文档

| 组件 | 用途 | 官方文档 |
|------|------|---------|
| **ib_async** | IBKR API 异步客户端 | [ib-insync docs](https://ib-insync.readthedocs.io/) |
| **OpenBB Platform** | 金融市场数据 | [OpenBB Docs](https://docs.openbb.co/platform) |
| **TradingAgents** | AI 多代理分析框架 | [GitHub Repo](https://github.com/TauricResearch/TradingAgents) |
| **Streamlit** | 数据应用前端 | [Streamlit Docs](https://docs.streamlit.io/) |
| **FastAPI** | 高性能 API 框架 | [FastAPI Docs](https://fastapi.tiangolo.com/) |

---

## ❓ 常见问题

### Q: Dashboard 打不开？
```bash
# 检查容器状态
docker ps | grep dashboard

# 查看日志
docker logs ibkr_dashboard --tail 50

# 重启
docker restart ibkr_dashboard
```

### Q: IBKR 连接失败？
- 确认 TWS/Gateway 已启动并登录
- 检查 API 设置中端口是否为 4002
- 确认 "Allow connections from localhost only" 已取消勾选（如果用 Docker）

### Q: TradingAgents 未安装？
```bash
pip install git+https://github.com/TauricResearch/TradingAgents.git
```

更多问题查看 [docs/operations.md](./docs/operations.md)

---

## 🤝 贡献指南

欢迎提交 PR！请确保：
1. 代码通过 `make lint` 检查
2. 新增功能包含单元测试
3. 更新相关文档

---

## 📄 License

MIT License - 详见 [LICENSE](LICENSE)

---

## 💬 联系方式

- Issues: [GitHub Issues](https://github.com/archyqx/ibkr-daily-agent/issues)
- Discussions: [GitHub Discussions](https://github.com/archyqx/ibkr-daily-agent/discussions)

---

**Made with ❤️ by archyqx**
