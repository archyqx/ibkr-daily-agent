# 系统架构与数据链路

本文档面向开发与运维人员，说明当前系统真实运行链路、关键模块职责，以及 `ib_async` 在项目中的具体落点。

## 总体架构

```text
Dashboard (Streamlit)
  -> 服务编排层 (services/*)
    -> 领域层 (libs/*)
      -> 基础设施 (PostgreSQL / Redis / IBKR Gateway)
      -> 外部组件 (OpenBB / TradingAgents / FRED)
```

## 关键链路（你当前最关心）

### 1) 持仓与行情链路

```text
Dashboard 持仓页
  -> IBKRAdapter 拉取持仓事实(账户、数量、成本)
  -> OpenBB 拉取主行情做估值
  -> 失败回退到 DB 快照价格
  -> 页面展示数据来源和 as-of 时间戳
```

代码落点：
- `services/dashboard/pages/2_持仓分析.py`
- `libs/broker/ibkr_adapter.py`
- `libs/data_services_domain/openbb_adapter.py`
- `libs/db/repo.py`

### 2) 交易执行与风控链路

```text
交易请求
  -> DNA 合规检查 (pre-trade gate)
  -> 通过则交给执行层
  -> 拒绝则返回阻断原因并记录审计
```

代码落点：
- `libs/execution/dna_compliance.py`
- `libs/policy/gates.py`
- `libs/policy/schemas.py`

### 3) 任务运行时链路

```text
分析任务/自动交易任务
  -> RedisTaskStore 持久化运行状态
  -> Dashboard 查询活跃任务和历史
```

代码落点：
- `libs/task_tracker/redis_store.py`

## `ib_async` 的真实使用位置

当前项目是明确接入了 `ib_async` 的，且主要集中在 broker 适配层：

1. 导入位置：`libs/broker/ibkr_adapter.py:18,38`
   - `from ib_async import IB, Order, Stock`

2. 建连位置：`libs/broker/ibkr_adapter.py:71-77`
   - `IB()` 实例化
   - `connect(host, port, clientId)` 建立到 IBKR Gateway/TWS 的 socket 连接

3. 持仓/订单等操作：`libs/broker/ibkr_adapter.py` 方法集合
   - `fetch_positions_snapshot`
   - `fetch_open_orders`
   - `submit_order`
   - `cancel_order`
   - `get_order_status`

结论：
- 当前真实链路是：
  `Dashboard / 服务层 -> IBKRAdapter(ib_async) -> IBKR Gateway/TWS`
- 不是 MCP 中间层交易架构；MCP 主要用于开发会话工具能力，不是运行时交易链路。

## 账户类型与持仓视图联动

当前通过可配置映射规则实现：
- 规则解析：`libs/account/account_type_mapper.py`
- 配置来源：`configs/account_dna.yaml` 的 `account_type_mapping`
- 视图类型：`long_term` / `short_term` / `aggregated`

## 部署与运行端口

- Dashboard: `8501`
- Data Services: `8001`
- PostgreSQL: `5432`
- Redis: `6379`
- IBKR Gateway/TWS: 常见 `4002`（以账户配置为准）

## 设计原则（简版）

- 持仓事实与行情估值分离（IBKR 持仓，OpenBB 主行情）
- 关键动作有审计轨迹（合规检查、任务状态、告警事件）
- 所有 UI 配置尽量可视化，避免手改 YAML 成为唯一入口
- 失败必须可降级，且页面必须标注来源与原因
