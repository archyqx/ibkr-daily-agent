# 三方组件集成说明

本文档给出项目已集成的三方组件、当前用途、接入方式、配置位置和官方文档链接。

## 1. Interactive Brokers + ib_async

### 用途
- 连接 IBKR Gateway/TWS
- 拉取账户持仓、订单、成交
- 执行下单/撤单

### 接入方式
- 库：`ib_async`
- 适配层：`libs/broker/ibkr_adapter.py`

### 配置位置
- `.env`：`IBKR_GATEWAY_HOST/PORT/CLIENT_ID/ACCOUNT_ID`
- `configs/account_dna.yaml`：账户与 broker 参数

### 官方文档
- IBKR API: https://interactivebrokers.github.io/tws-api/
- ib-insync/ib_async 参考: https://ib-insync.readthedocs.io/

## 2. OpenBB Platform

### 用途
- 主行情源（历史价/估值）
- 新闻与宏观（FRED）数据接口

### 接入方式
- 适配层：`libs/data_services_domain/openbb_adapter.py`
- 页面调用：`services/dashboard/pages/2_持仓分析.py`

### 配置位置
- 页面：`services/dashboard/pages/6_数据与模型配置.py`
- 配置：`configs/account_dna.yaml`
  - `api_services.openbb`
  - `market_data.openbb`

### 官方文档
- OpenBB Platform Docs: https://docs.openbb.co/platform

## 3. TradingAgents

### 用途
- 多代理金融分析
- 输出 buy/sell/hold + 置信度 + 分析报告

### 接入方式
- 适配层：`libs/tradingagents_adapter/analyzer.py`
- 页面调用：`services/dashboard/pages/2_持仓分析.py`

### 配置位置
- 页面：`services/dashboard/pages/6_数据与模型配置.py`
- 配置：`configs/account_dna.yaml`
  - `api_services.tradingagents`
  - `tradingagents`

### 官方文档
- GitHub: https://github.com/TauricResearch/TradingAgents

## 4. Redis

### 用途
- 任务运行时状态存储（活跃任务、历史任务）
- 缓存与低延迟查询

### 接入方式
- 存储层：`libs/task_tracker/redis_store.py`
- 容器：`docker-compose-data.yml` 中 `redis`

### 配置位置
- `.env`：`REDIS_HOST/REDIS_PORT`
- `docker-compose-data.yml`

### 官方文档
- Redis Docs: https://redis.io/docs/

## 5. PostgreSQL

### 用途
- 持久化业务数据（持仓快照、告警、定投计划等）

### 接入方式
- 仓储：`libs/db/repo.py`
- 迁移：`infra/migrations/*.sql`

### 配置位置
- `.env`：`POSTGRES_*`
- `docker-compose-data.yml`

### 官方文档
- PostgreSQL Docs: https://www.postgresql.org/docs/

## 6. Streamlit / FastAPI

### 用途
- Streamlit: Dashboard UI
- FastAPI: 数据服务 API

### 接入方式
- Dashboard 入口：`services/dashboard/app.py`
- Data Services 入口：`services/data_services/app/main.py`

### 官方文档
- Streamlit: https://docs.streamlit.io/
- FastAPI: https://fastapi.tiangolo.com/

## 7. 当前链路总结（运行时）

```text
Dashboard/服务层
  -> IBKRAdapter (ib_async)
    -> IBKR Gateway/TWS

持仓估值：
  持仓事实来自 IBKR，行情估值优先 OpenBB
```

这也是你当前项目最关键的集成特征：
- `ib_async` 负责 IBKR 交易与持仓事实
- OpenBB 负责主行情估值与基准数据
