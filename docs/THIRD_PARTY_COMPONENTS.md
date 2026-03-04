# 三方组件集成指南

> 🔌 IBKR Daily Agent 依赖的所有外部组件及其配置方法

---

## 📦 组件总览

| 组件 | 用途 | 安装方式 | 配置复杂度 |
|------|------|---------|-----------|
| **IB Gateway** | IBKR API 网关 | 官方安装脚本 | ⭐⭐⭐ |
| **OpenBB** | 金融市场数据 | uv pip install | ⭐ |
| **TradingAgents** | AI 多代理分析 | GitHub 安装 | ⭐⭐ |
| **Redis** | 任务追踪缓存 | Docker | ⭐ |
| **PostgreSQL** | 持久化数据存储 | Docker | ⭐ |
| **ib_async** | IBKR Python SDK | pip install | ⭐ |

---

## 1. IB Gateway

### 用途
- 连接 IBKR 交易服务器
- 获取持仓、订单、成交数据
- 提交和管理订单

### 安装位置
```
/home/coral/ibgateway/
```

### 安装步骤

**1. 下载安装脚本**
```bash
mkdir -p /home/coral/ibgateway
cd /home/coral/ibgateway
# 下载：ibgateway-stable-standalone-linux-x64.sh
```

**2. 运行安装**
```bash
chmod +x ibgateway-stable-standalone-linux-x64.sh
bash ibgateway-stable-standalone-linux-x64.sh -q
```

**3. 验证安装**
```bash
ls -la /home/coral/ibgateway/
# 应包含：ibgateway, jars/, data/, logs/
```

### 配置文件
```bash
# configs/ibg.env
IBG_USER='DU1234567'           # IBKR 用户名
IBG_PASSWORD='YourPassword'    # IBKR 密码
IBG_TRADING_MODE='paper'       # paper 或 live
IBG_API_PORT='4002'
IBG_API_HOST='127.0.0.1'
IBG_CLIENT_ID='1'
```

### 启动命令
```bash
source configs/ibg.env
./scripts/ibgateway-start.sh
```

### 测试连接
```bash
./scripts/ibgateway-status.sh
```

### 详细文档
📖 [IB Gateway 完全指南](docs/IBGATEWAY_GUIDE.md)

---

## 2. OpenBB

### 用途
- 主行情数据源（历史价格、估值）
- 新闻和宏观数据（FRED）
- 基准指数数据（SPY、QQQ 等）

### 环境位置
```
/home/coral/ibkr-daily-agent/.venvs/openbb/
```

### 安装命令
```bash
cd /home/coral/ibkr-daily-agent/.venvs/openbb
uv venv --python 3.11
source .venv/bin/activate
uv pip install openbb
```

### 验证安装
```bash
python -c "import openbb; print('OpenBB 版本:', openbb.__version__)"
```

### 测试数据获取
```bash
python -c "
import openbb
# 获取 AAPL 历史价格
data = openbb.equity.price.historical('AAPL', provider='yfinance')
print(data.tail())
"
```

### 配置数据源

**默认配置**（无需修改）：
```yaml
# configs/account_dna.yaml
market_data:
  openbb:
    provider: yfinance  # 免费数据源
```

**可选：配置商业数据源**：
```bash
# 编辑 OpenBB 配置
vim ~/.openbb_platform/user_settings.json
```

```json
{
  "credentials": {
    "polygon_api_key": "your_polygon_key",
    "fmp_api_key": "your_fmp_key",
    "fred_api_key": "your_fred_key"
  }
}
```

### 在本项目中的使用

**代码示例**：
```python
from libs.data_services_domain.openbb_adapter import OpenBBAdapter

adapter = OpenBBAdapter()

# 获取历史价格
prices = adapter.get_historical_price('AAPL', start_date='2026-01-01')

# 获取汇率
usd_cny = adapter.get_usd_cny_rate()

# 获取公司新闻
news = adapter.get_company_news('AAPL')
```

### 官方文档
🔗 [OpenBB Platform Docs](https://docs.openbb.co/platform)

---

## 3. TradingAgents

### 用途
- 多代理金融分析框架
- 输出 Buy/Sell/Hold 决策
- 生成投资分析报告

### 环境位置
```
/home/coral/ibkr-daily-agent/.venvs/tradingagents/
```

### 安装命令
```bash
cd /home/coral/ibkr-daily-agent/.venvs/tradingagents
uv venv --python 3.11
source .venv/bin/activate
uv pip install git+https://github.com/TauricResearch/TradingAgents.git
```

### 验证安装
```bash
python -c "import tradingagents; print('TradingAgents 已安装')"
```

### 配置 LLM Provider

**方式 1：环境变量**
```bash
export OPENAI_API_KEY='sk-...'
export LLM_PROVIDER='openai'
```

**方式 2：配置文件**
```yaml
# configs/account_dna.yaml
tradingagents:
  enabled: true
  llm_provider: openai      # openai / anthropic / gemini
  model_hint: 'gpt-4o-mini'
  timeout_seconds: 240
```

### 测试分析
```bash
python -c "
from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents import default_config
import os

os.environ['OPENAI_API_KEY'] = 'sk-...'

config = default_config.DEFAULT_CONFIG.copy()
config['llm_provider'] = 'openai'

ta = TradingAgentsGraph(debug=False, config=config)
_, result = ta.propagate('AAPL', '2026-03-05')

print('决策:', result.decision)
print('置信度:', result.confidence)
print('报告:', result.analysis_report[:200])
"
```

### 在本项目中的使用

**Evidence Pack 集成**：
```python
from libs.evidence import EvidencePackBuilder, DecisionSynthesizer

# 构建证据包
builder = EvidencePackBuilder()
pack = await builder.build(
    symbol='AAPL',
    include_tier0=True,  # 价格 + 持仓
    include_tier1=True,  # 技术指标
    include_tier2=True,  # AI 分析
)

# 合成决策
synthesizer = DecisionSynthesizer()
result = synthesizer.synthesize(pack, include_user_position=True)

print('最终决策:', result.final_decision)
print('操作建议:', result.action_recommendation)
```

### 官方文档
🔗 [TradingAgents GitHub](https://github.com/TauricResearch/TradingAgents)

---

## 4. Redis

### 用途
- 任务运行时状态存储
- 缓存分析结果
- 低延迟查询

### 安装方式（Docker）
```bash
docker compose -f docker-compose-data.yml up -d redis
```

### 配置
```bash
# .env
REDIS_HOST=localhost
REDIS_PORT=6379
```

### 测试连接
```bash
docker exec -it ibkr_redis redis-cli ping
# 应输出：PONG
```

### 在本项目中的使用

**任务追踪**：
```python
from libs.task_tracker.redis_store import RedisTaskStore

store = RedisTaskStore()

# 创建任务
task = store.create_task(
    task_type='tradingagents_analysis',
    payload={'symbol': 'AAPL'},
)

# 更新状态
store.update_task_status(task.id, 'completed')

# 查询任务
task = store.get_task(task.id)
```

### 官方文档
🔗 [Redis Docs](https://redis.io/docs/)

---

## 5. PostgreSQL

### 用途
- 持久化业务数据
- 持仓快照、订单记录
- 分析结果、告警历史

### 安装方式（Docker）
```bash
docker compose -f docker-compose-data.yml up -d postgres
```

### 配置
```bash
# .env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=ibkr_daily
POSTGRES_USER=ibkr
POSTGRES_PASSWORD=your_password
```

### 测试连接
```bash
docker exec -it ibkr_postgres psql -U ibkr -d ibkr_daily -c '\dt'
```

### 数据库迁移
```bash
cd /home/coral/ibkr-daily-agent
python -m apps.console.migrate_db
```

### 在本项目中的使用

**数据仓储**：
```python
from libs.db.repo import latest_positions_snapshot, save_analysis_result

# 查询持仓快照
positions = latest_positions_snapshot(account_id='DU1234567')

# 保存分析结果
save_analysis_result(
    symbol='AAPL',
    decision='buy',
    confidence=0.85,
    report='...',
)
```

### 官方文档
🔗 [PostgreSQL Docs](https://www.postgresql.org/docs/)

---

## 6. ib_async

### 用途
- IBKR Python SDK（异步版本）
- 连接 IB Gateway
- 执行交易操作

### 安装方式
```bash
cd /home/coral/ibkr-daily-agent/.venvs/ibkr-daily
uv pip install ib_async
```

### 验证安装
```bash
python -c "import ib_async; print('ib_async 版本:', ib_async.__version__)"
```

### 在本项目中的使用

**IBKR Adapter**：
```python
from libs.broker.ibkr_adapter import IBKRAdapter

adapter = IBKRAdapter(host='127.0.0.1', port=4002, client_id=1)

# 连接
adapter.connect()

# 获取持仓
positions = adapter.fetch_positions_snapshot(account_id='DU1234567')

# 提交订单
order_id = adapter.place_order(
    symbol='AAPL',
    side='buy',
    quantity=100,
    order_type='limit',
    limit_price=170.0,
)

# 断开连接
adapter.disconnect()
```

### 官方文档
🔗 [ib-insync Docs](https://ib-insync.readthedocs.io/)

---

## 🔗 组件交互图

```
┌─────────────────────────────────────────────────────────────────┐
│                         用户层 (Dashboard)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │   Streamlit  │  │   CLI Tools  │  │   Scheduled Jobs     │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────┬───────────┘  │
└─────────┼─────────────────┼─────────────────────┼──────────────┘
          │                 │                     │
          └─────────────────┼─────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                        服务层 (Service Layer)                    │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              FastAPI Data Services (Port 8001)          │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                       领域层 (Domain Layer)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ IBKR Adapter │  │ OpenBB       │  │ TradingAgents        │  │
│  │ (ib_async)   │  │ (yfinance)   │  │ (Multi-Agent LLM)    │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────┬───────────┘  │
└─────────┼─────────────────┼─────────────────────┼──────────────┘
          │                 │                     │
          ▼                 ▼                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                      基础设施层 (Infra Layer)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ IB Gateway   │  │ Redis        │  │ PostgreSQL           │  │
│  │ Port 4002    │  │ Port 6379    │  │ Port 5432            │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 快速启动所有组件

### 1. 启动基础设施
```bash
docker compose -f docker-compose-data.yml up -d
sleep 30  # 等待初始化
```

### 2. 启动 IB Gateway
```bash
source configs/ibg.env
./scripts/ibgateway-start.sh
```

### 3. 运行数据库迁移
```bash
source .venvs/ibkr-daily/.venv/bin/activate
python -m apps.console.migrate_db
```

### 4. 启动 Dashboard
```bash
streamlit run services/dashboard/app.py --server.port=8501
```

### 5. 访问 Dashboard
```
http://localhost:8501
```

---

## 📋 配置检查清单

启动前确认以下配置已完成：

### IB Gateway
- [ ] 已安装到 `/home/coral/ibgateway/`
- [ ] 已创建 `configs/ibg.env`
- [ ] 已配置 `IBG_USER` 和 `IBG_PASSWORD`
- [ ] 已设置 `IBG_TRADING_MODE='paper'`（首次使用）
- [ ] IB Gateway 已启动并运行
- [ ] API 设置中已勾选 `Enable ActiveX and Socket Clients`

### OpenBB
- [ ] 已创建虚拟环境 `.venvs/openbb/`
- [ ] 已安装 `openbb` 包
- [ ] 测试导入成功

### TradingAgents
- [ ] 已创建虚拟环境 `.venvs/tradingagents/`
- [ ] 已安装 `tradingagents` 包
- [ ] 已配置 `OPENAI_API_KEY` 或其他 LLM API Key

### Redis
- [ ] Docker 容器已启动
- [ ] `redis-cli ping` 返回 `PONG`

### PostgreSQL
- [ ] Docker 容器已启动
- [ ] 数据库已创建
- [ ] 迁移已运行

---

## 🔧 故障排查

### IB Gateway 连接失败
```bash
# 检查状态
./scripts/ibgateway-status.sh

# 查看日志
tail -100 /home/coral/ibgateway/logs/ibgateway.log

# 检查端口
netstat -tuln | grep 4002
```

### OpenBB 数据获取失败
```bash
cd /home/coral/ibkr-daily-agent/.venvs/openbb
source .venv/bin/activate
python -c "import openbb; print(openbb.equity.price.historical('AAPL').tail())"
```

### TradingAgents 分析失败
```bash
cd /home/coral/ibkr-daily-agent/.venvs/tradingagents
source .venv/bin/activate
export OPENAI_API_KEY='sk-...'
python -c "
from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents import default_config
config = default_config.DEFAULT_CONFIG.copy()
config['llm_provider'] = 'openai'
ta = TradingAgentsGraph(debug=False, config=config)
_, result = ta.propagate('AAPL', '2026-03-05')
print(result.decision)
"
```

### Redis 连接失败
```bash
docker ps | grep redis
docker logs ibkr_redis
```

### PostgreSQL 连接失败
```bash
docker ps | grep postgres
docker logs ibkr_postgres
```

---

## 📚 相关文档

- [IB Gateway 完全指南](docs/IBGATEWAY_GUIDE.md)
- [环境配置指南](docs/SETUP_GUIDE.md)
- [快速入门](docs/quickstart.md)
- [运维指南](docs/operations.md)

---

**最后更新**: 2026-03-05
