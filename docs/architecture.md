# 系统架构与数据链路

本文档面向开发与运维人员，说明当前系统真实运行链路、关键模块职责，以及 `ib_async` 在项目中的具体落点。

---

## 🎯 为什么需要适配层？（直接调用 ib_async 的问题）

### ❌ 直接在业务代码中使用 ib_async

```python
# 问题示例：强耦合、难测试、无容错
from ib_async import IB, Stock, Order

ib = IB()
ib.connect('127.0.0.1', 4002, clientId=1)
stock = Stock('AAPL', 'SMART', 'USD')
order = Order(action='BUY', totalQuantity=100, orderType='MKT')
trade = ib.placeOrder(stock, order)
```

**存在的问题**：
1. **强耦合** - 业务逻辑与 IBKR API 细节绑定，换券商需改 N 处代码
2. **难测试** - 无法 mock，单元测试必须连真实 TWS
3. **无容错** - 网络抖动、连接断开直接导致崩溃
4. **类型混乱** - `ib_async` 返回复杂对象树，业务层难以处理
5. **无扩展性** - 加缓存、日志、监控都要侵入业务代码

### ✅ 通过适配层调用（本项目做法）

```python
from libs.broker.ibkr_adapter import IBKRAdapter

adapter = IBKRAdapter(host='127.0.0.1', port=4002, client_id=1)
adapter.connect()
positions = adapter.fetch_positions_snapshot(account_id='U123456')
# 返回标准化的 PositionSnapshot Pydantic 对象列表
```

**优势对比**：

| 维度 | 直接调用 ib_async | 使用适配层 |
|------|------------------|-----------|
| **解耦** | 业务代码知道 IB API 细节 | 只依赖抽象接口 `BrokerAdapter` |
| **可测试** | 必须连 TWS | 可用 `MockAdapter` 完全隔离测试 |
| **容错** | 自己处理重连、异常 | 内置自动重连、异常转换 |
| **可替换** | 换券商改 N 处 | 只改适配器实现类 |
| **类型安全** | 动态对象 | Pydantic Schema 校验 |
| **扩展** | 难加功能 | 易加缓存、日志、监控、熔断 |

### 实际场景价值

**场景1：开发阶段**
- 没有 IBKR 账户的开发者 → 使用 `MockAdapter` 继续开发 Dashboard

**场景2：回测需求**
- 历史数据回放时 → 用 `BacktestAdapter` 替换 `IBKRAdapter`，业务代码零改动

**场景3：多券商支持**
- 同时管理 IBKR + Alpaca 账户 → 统一通过 `BrokerAdapter` 接口调用

---

## 🏗️ 完整系统架构

### 总体架构图

```mermaid
flowchart TB
    subgraph User["👤 用户层"]
        Dashboard["📊 Streamlit Dashboard<br/>Port 8501"]
        CLI["🖥️ CLI Tools"]
        Scheduler["⏰ 定时任务"]
    end

    subgraph Service["⚙️ 服务层"]
        FastAPI["🚀 FastAPI Services<br/>Port 8001"]
    end

    subgraph Domain["📦 领域层"]
        Adapter["🔌 Broker Adapter<br/>ib_async 封装"]
        Policy["📋 Policy Gates<br/>DNA合规检查"]
        Rebalancer["🔄 Rebalancer<br/>定投/调仓"]
        Tracker["📡 Task Tracker<br/>Redis任务追踪"]
        Analyzer["🤖 AI Analyzer<br/>TradingAgents"]
    end

    subgraph Data["💾 数据层"]
        Postgres["🐘 PostgreSQL<br/>持仓/订单/告警"]
        Redis["🔴 Redis<br/>任务/缓存"]
    end

    subgraph External["🌐 外部系统"]
        IBKR["🏦 IBKR Gateway/TWS<br/>Port 4002"]
        OpenBB["📈 OpenBB Platform"]
        TA["🧠 TradingAgents"]
        FRED["📊 FRED 经济数据"]
    end

    Dashboard --> FastAPI
    CLI --> FastAPI
    Scheduler --> FastAPI
    
    FastAPI --> Adapter
    FastAPI --> Policy
    FastAPI --> Rebalancer
    FastAPI --> Tracker
    FastAPI --> Analyzer
    
    Adapter --> IBKR
    Analyzer --> TA
    
    Adapter -.-> Postgres
    Rebalancer -.-> Postgres
    Tracker -.-> Redis
    
    FastAPI -.-> OpenBB
    FastAPI -.-> FRED
```

---

## 🔄 核心数据流详解

### 1. 持仓获取流程

```mermaid
sequenceDiagram
    actor User
    participant Dashboard
    participant IBKRAdapter
    participant ib_async
    participant IBKR_GW as IBKR Gateway
    participant OpenBB
    participant DB as PostgreSQL

    User->>Dashboard: 查看持仓
    Dashboard->>IBKRAdapter: fetch_positions_snapshot()
    
    alt IBKR 连接正常
        IBKRAdapter->>ib_async: IB.connect()
        ib_async->>IBKR_GW: Socket API
        IBKR_GW-->>ib_async: Position[]
        ib_async-->>IBKRAdapter: Raw positions
        IBKRAdapter->>IBKRAdapter: 转换为 PositionSnapshot
    else IBKR 不可用
        IBKRAdapter->>DB: 读取最新快照
        DB-->>IBKRAdapter: Cached positions
    end
    
    IBKRAdapter-->>Dashboard: PositionSnapshot[]
    
    Dashboard->>OpenBB: 获取实时价格
    OpenBB-->>Dashboard: Price data
    Dashboard->>Dashboard: 计算市值/盈亏
    Dashboard-->>User: 展示持仓分析
```

**代码落点**：
- `services/dashboard/pages/2_持仓分析.py:60` - Dashboard 调用入口
- `libs/broker/ibkr_adapter.py:71-82` - Adapter 连接逻辑
- `libs/broker/ibkr_adapter.py:130-180` - 获取持仓并转换格式

---

### 2. 交易执行流程（含 DNA 合规检查）

```mermaid
sequenceDiagram
    actor User
    participant Dashboard
    participant DNACompliance
    participant PolicyGates
    participant IBKRAdapter
    participant IBKR_GW as IBKR Gateway
    participant Redis

    User->>Dashboard: 提交买单 AAPL x100
    Dashboard->>DNACompliance: check_order()
    
    DNACompliance->>PolicyGates: run_pretrade_gate()
    PolicyGates->>PolicyGates: 检查 max_position_pct
    PolicyGates->>PolicyGates: 检查 cash_ratio
    PolicyGates->>PolicyGates: 检查 risk_mode
    PolicyGates-->>DNACompliance: GateResult
    
    DNACompliance->>DNACompliance: 检查 account_type 规则
    
    alt 合规检查通过
        DNACompliance-->>Dashboard: PASS
        Dashboard->>IBKRAdapter: place_order()
        IBKRAdapter->>IBKR_GW: Submit order
        IBKR_GW-->>IBKRAdapter: Order confirmed
        IBKRAdapter-->>Dashboard: OrderSnapshot
        Dashboard->>Redis: 记录交易任务完成
    else 合规检查失败
        DNACompliance-->>Dashboard: BLOCK + reasons
        Dashboard-->>User: 显示违规原因
    end
```

**代码落点**：
- `libs/execution/dna_compliance.py:65-140` - 合规检查主逻辑
- `libs/policy/gates.py:103-138` - 预交易门控规则
- `libs/broker/ibkr_adapter.py:259-320` - 下单执行

---

### 3. AI 分析任务流程

```mermaid
sequenceDiagram
    actor User
    participant Dashboard
    participant TaskTracker
    participant TradingAgents
    participant LLM1["LLM Provider 1<br/>OpenAI"]
    participant LLM2["LLM Provider 2<br/>Gemini"]
    participant Postgres

    User->>Dashboard: 请求分析 AAPL
    Dashboard->>TaskTracker: create_task(analysis)
    TaskTracker-->>Dashboard: task_id
    
    par 并行分析
        Dashboard->>TradingAgents: analyze(provider=openai)
        TradingAgents->>LLM1: API call
        LLM1-->>TradingAgents: Result
    and
        Dashboard->>TradingAgents: analyze(provider=gemini)
        TradingAgents->>LLM2: API call
        LLM2-->>TradingAgents: Result
    end
    
    TradingAgents->>TradingAgents: 加权共识
    TradingAgents-->>Dashboard: AnalysisResult
    
    Dashboard->>Postgres: 持久化分析结果
    Dashboard->>TaskTracker: update_task(completed)
    Dashboard-->>User: 展示决策建议
```

**代码落点**：
- `libs/tradingagents_adapter/analyzer.py:70-87` - 分析执行
- `libs/task_tracker/redis_store.py:58-85` - 任务追踪

---

## 📐 模块职责划分

### 分层架构表

| 层级 | 模块 | 职责 | 关键技术 |
|------|------|------|---------|
| **表示层** | `services/dashboard/` | Web UI、用户交互 | Streamlit |
| **应用层** | `services/data_services/` | API 路由、请求校验 | FastAPI |
| **领域层** | `libs/broker/` | 券商适配、连接管理 | ib_async |
| | `libs/policy/` | 风控规则、合规检查 | Pydantic |
| | `libs/rebalancer/` | 定投、调仓策略 | 自定义算法 |
| | `libs/task_tracker/` | 任务状态追踪 | Redis |
| | `libs/account/` | 账户类型映射 | YAML 配置 |
| **数据层** | `libs/db/` | 数据库访问 | psycopg |
| | `libs/schemas/` | 数据模型定义 | Pydantic |
| **基础设施** | Docker Compose | 服务编排 | Docker |
| | PostgreSQL | 关系型数据 | Postgres 14+ |
| | Redis | 缓存、队列 | Redis 7+ |

---

## 🔌 适配器模式详解

### 类图

```mermaid
classDiagram
    class BrokerAdapter {
        <<Protocol>>
        +connect()
        +heartbeat()
        +fetch_positions_snapshot(account_id) List~PositionSnapshot~
        +fetch_open_orders(account_id) List~OrderSnapshot~
        +place_order(order) OrderSnapshot
        +cancel_order(order_id)
    }
    
    class IBKRAdapter {
        -host: str
        -port: int
        -client_id: int
        -_ib: IB
        +connect()
        +disconnect()
        +fetch_positions_snapshot(account_id)
        +place_order(order)
        -_ensure_connected()
    }
    
    class MockAdapter {
        +connect()
        +fetch_positions_snapshot(account_id)
        +place_order(order)
    }
    
    BrokerAdapter <|.. IBKRAdapter
    BrokerAdapter <|.. MockAdapter
    
    IBKRAdapter ..> IB : uses
    IBKRAdapter ..> PositionSnapshot : returns
```

### 关键设计决策

**1. 为什么用 Protocol 而不是抽象类？**
```python
# Protocol 允许鸭子类型，无需继承
class BrokerAdapter(Protocol):
    def connect(self) -> None: ...

# 任何实现了 connect() 的类都符合协议
# 降低耦合，提高灵活性
```

**2. 为什么要包装 PositionSnapshot？**
```python
# ib_async 返回复杂对象树
position = ib.positions()[0]  # Position object
# position.contract.conId, position.contract.symbol...

# 我们转换为扁平的 Pydantic 模型
PositionSnapshot(
    symbol="AAPL",
    quantity=100,
    avg_cost=150.0,
    market_price=155.0,
    # ... 业务关心的字段
)
```

**3. 自动重连机制**
```python
def _ensure_connected(self) -> None:
    if not self.is_connected:
        if self._auto_reconnect and self._reconnect_count < self._max_reconnect_attempts:
            self.connect()
            self._reconnect_count += 1
        else:
            raise RuntimeError("连接已断开且无法重连")
```

---

## 🔗 外部组件集成点

| 组件 | 集成位置 | 配置方式 | 官方文档链接 |
|------|---------|---------|-------------|
| **ib_async** | `libs/broker/ibkr_adapter.py` | `.env` / `configs/account_dna.yaml` | [ib-insync docs](https://ib-insync.readthedocs.io/) |
| **OpenBB** | `libs/data_services_domain/openbb_adapter.py` | `configs/account_dna.yaml` → `market_data.openbb` | [OpenBB Docs](https://docs.openbb.co/platform) |
| **TradingAgents** | `libs/tradingagents_adapter/analyzer.py` | `configs/account_dna.yaml` → `tradingagents` | [GitHub Repo](https://github.com/TauricResearch/TradingAgents) |
| **yfinance** | OpenBB provider 内部 | 无需单独配置 key（公开数据） | [yfinance docs](https://pypi.org/project/yfinance/) |
| **FRED** | `libs/data_services_domain/openbb_adapter.py` | `configs/account_dna.yaml` → `api_keys.fred` | [FRED API](https://fred.stlouisfed.org/docs/api/api_key.html) |

---

## 🎨 Dashboard 首页架构（当前 vs 优化）

### 当前首页结构

```mermaid
flowchart LR
    subgraph Sidebar["侧边栏"]
        Nav["导航菜单"]
        QuickActions["快捷操作"]
    end
    
    subgraph Main["主内容区"]
        Metrics["4个指标卡片<br/>净资产/现金/市值/盈亏"]
        QuickNav["快速导航文字"]
        Status["系统状态文字"]
    end
```

### 优化后的首页架构

```mermaid
flowchart TB
    subgraph Header["顶部栏"]
        AccountSelector["账户选择器<br/>全部/长线/短线"]
        SystemStatus["系统状态指示灯"]
    end
    
    subgraph MainContent["主内容区"]
        subgraph MetricsRow["指标行"]
            M1["💰 净资产"]
            M2["💵 可用现金"]
            M3["📈 持仓市值"]
            M4["📊 今日盈亏"]
        end
        
        subgraph TaskBoard["任务看板"]
            Running["▶️ 运行中 (2)<br/>- AAPL 分析...<br/>- 定投执行..."]
            Pending["⏳ 待执行 (3)<br/>- 09:30 开盘扫描<br/>- 14:00 再平衡检查"]
            Recent["✅ 最近完成<br/>- QQQ 分析完成<br/>- SPY 定投成功"]
        end
        
        subgraph OrdersPanel["限价单面板"]
            Order1["AAPL BUY $150<br/>状态: 未成交 | 已分析 ✅"]
            Order2["TSLA SELL $250<br/>状态: 部分成交 | 未分析 ⚠️"]
        end
    end
    
    subgraph Sidebar["侧边栏增强"]
        Nav["导航菜单"]
        ExternalLinks["外部指南<br/>🔗 OpenBB Docs<br/>🔗 TradingAgents"]
        QuickActions["快捷操作"]
    end
```

---

## 🚦 性能考虑

### 连接池管理
- **IBKR**: 单连接（TWS/Gateway 限制），长连接保持
- **PostgreSQL**: 连接池（默认 10 连接）
- **Redis**: 连接复用，pipeline 批量操作

### 缓存策略
- **行情数据**: TTL 300s（OpenBB 缓存）
- **持仓快照**: 实时优先，失败回退到 DB
- **AI 分析结果**: 同一标的 1 小时内不复分析

### 异步处理
- AI 分析走后台任务（Redis + TaskTracker）
- 订单执行同步返回，状态异步更新
