# IBKR Daily Agent 项目总览

## 项目简介

IBKR Daily Agent 是一个面向 IBKR 账户的日内/日级交易辅助系统，核心目标是将“事实采集、概率研判、风险门控、报告生成、执行建议/自动执行、交易后归因”串成闭环。系统同时提供 Dashboard 页面用于账户配置、持仓分析、定期分析与自动交易开关管理。

## 架构图

```mermaid
flowchart LR
    A[外部数据源\n新闻/公告/行情] --> B[data_services\n采集与标准化]
    B --> C[(Postgres)]
    B --> D[(Redis)]

    C --> E[odds_engine\n情景概率计算]
    C --> F[risk_engine\n风控门控与暴露评估]
    E --> G[report_service\n日报生成]
    F --> G

    E --> H[execution_engine\n建议/自动执行]
    F --> H
    H --> I[tca_engine\n滑点与执行归因]
    I --> C

    J[Dashboard\nStreamlit] --> K[configs/account_dna.yaml]
    J --> H
    L[libs/portfolio/beta_calculator.py] --> F
    M[libs/execution/auto_control.py] --> H
```

## 功能列表

- 数据采集与证据治理：对事件与证据做标准化、去重、分层可信度管理。
- 概率与风控：基于事件计算情景概率，叠加风险门控、相关性与尾部风险检查。
- 报告输出：生成带证据引用的每日简报（事实、观察、风险、建议）。
- 执行与归因：执行引擎产出（或模拟）交易意图，TCA 引擎记录滑点与执行质量。
- Dashboard 管理：
  - 账户配置页面
  - 持仓分析页面
  - 定期分析页面
  - 系统设置页面
  - 自动交易页面（新增）
- 新增账户策略维度：`account_types.long_term` 与 `account_types.short_term`。
- 新增自动交易总控：`auto_trading` 开关、分类开关、限额与告警。

## 集成的轮子说明

- `streamlit`：Dashboard 快速构建与交互。
- `pandas`：时间序列与收益率计算。
- `yfinance`（可选）：获取标的与基准历史数据，用于 Beta 估算。
- `PyYAML`：YAML 配置读写。
- `docker-compose`：本地基础设施编排（Postgres、Redis、服务）。

说明：`libs/portfolio/beta_calculator.py` 在未安装 `yfinance` 或拉取失败时会回退到默认 Beta（1.0），确保流程可运行。

## 配置指南

核心配置文件：`configs/account_dna.yaml`

### 1) 账户类型配置

- `account_types.long_term`：长线账户（默认开启，`max_beta: 0.8`，周频调仓）
- `account_types.short_term`：短线账户（默认开启，`max_beta: 1.5`，日频调仓）

### 2) 自动交易配置

- `auto_trading.enabled`：自动交易总开关。
- `auto_trading.confirmation_required`：超限交易是否需要二次确认。
- `auto_trading.toggles.*`：按账户类型与操作类型分别开关。
- `auto_trading.limits`：
  - `daily_trade_limit`
  - `single_trade_max_usd`
  - `daily_volume_max_usd`

### 3) 告警配置

- `alerts.email`：邮件告警与收件人列表。
- `alerts.webhook`：Webhook 告警。
- `alerts.conditions`：
  - `large_trade_usd`
  - `daily_loss_pct`
  - `risk_gate_rejected`

### 4) Dashboard 使用说明

在 `services/dashboard/pages/5_自动交易.py` 页面中可完成：

- 全局自动交易启停
- 长线/短线买卖与调仓开关
- 每日次数、单笔金额、每日总交易量限额
- 邮件/Webhook 与告警阈值设置

点击“保存配置”后会落盘到 `configs/account_dna.yaml`。
