# IBKR Daily Agent 功能说明

## 📊 核心功能模块

### 1. 账户类型与持仓视图联动

**功能描述**：支持长线/短线/总账户三种视图的灵活切换和配置。

**关键特性**：
- **智能账户识别**：通过账户ID模式匹配（如 `*LT*` 自动识别为长线账户）
- **视图差异化展示**：
  - 长线账户：允许调仓，Beta 上限 0.8，周频再平衡
  - 短线账户：仅买卖不调仓，Beta 上限 1.5，日频监控
  - 总账户视图：聚合所有子账户，全局风控视角
- **可配置映射规则**：支持通配符和正则表达式定义账户类型

**配置位置**：`configs/account_dna.yaml`
```yaml
account_type_mapping:
  rules:
    - name: "长线账户规则"
      account_id_pattern: "*LT*"
      account_type: "long_term"
      priority: 10
  views:
    long_term:
      display_name: "长线账户"
      allowed_sides: ["buy", "sell", "rebalance"]
      max_beta: 0.8
```

---

### 2. 任务运行时查询系统

**功能描述**：基于 Redis 的实时任务追踪和历史查询。

**关键特性**：
- **任务类型覆盖**：
  - TradingAgents 分析任务
  - 自动化交易执行
  - 定投计划执行
  - 再平衡调仓
- **实时状态追踪**：pending → running → completed/failed/cancelled
- **进度可视化**：百分比进度条 + 预计完成时间
- **历史回溯**：保留最近 1000 条任务记录
- **自动过期**：24 小时自动清理活跃任务

**技术实现**：
- 存储：Redis (db=0)
- Key 前缀：`ibkr:task:`
- 数据结构：TaskInfo (JSON 序列化)

**Dashboard 查看**：页面侧边栏显示当前运行任务数，点击展开详情

---

### 3. 交易前 DNA 合规检查

**功能描述**：每笔交易执行前自动检查是否符合账户 DNA 预设规则。

**检查维度**：

| 检查项 | 约束来源 | 阻断级别 |
|--------|---------|---------|
| 单票仓位上限 | `max_single_position_pct` | Hard Block |
| 总暴露上限 | `max_gross/net_exposure_pct` | Hard Block |
| 现金比例下限 | 由暴露上限反推 | Hard Block |
| 风险模式限制 | `risk_policy.regime_modes` | Hard/Soft Block |
| 行为标签拦截 | chase_high / falling_knife | Soft Block |
| 事件窗口提醒 | earnings_within_days | Confirmation |
| 账户类型限制 | 长线/短线操作权限差异 | Hard Block |

**输出结果**：
- ✅ **PASS**：直接放行
- ⚠️ **REVIEW**：需人工确认（软阻断）
- ❌ **BLOCK**：硬阻断，禁止执行

**审计追踪**：每次检查生成完整报告，包含：
- 交易前后组合状态对比
- 具体违规项说明
- 决策建议及置信度

---

### 4. 行情数据源管理

**主数据源：OpenBB**
- Provider 可选：yfinance(默认)、tiingo、iex、polygon、fmp
- 缓存策略：TTL 300s，失败自动降级
- FRED 宏观数据：利率、就业、通胀指标

**回退链路**：
```
OpenBB 实时 → DB 缓存快照 → 标记不可用
```

**数据来源标识**：UI 明确展示持仓来源、价格来源、基准来源及 as-of 时间戳

---

### 5. TradingAgents AI 分析

**调用模式**：
1. **本地模式**：直接 Python import（默认）
2. **API 模式**：HTTP 调用远程服务（可扩展）

**多 LLM 配置**：
- 支持同时配置多个 provider（OpenAI/Gemini/Claude 等）
- 预留交叉验证框架（加权投票共识）
- 成本预算控制：每日/单次上限

**分析流程**：
1. 用户选择标的 → 触发分析
2. 并行调用多个 agent（基本面/情绪/新闻/技术面）
3. 多空辩论生成决策
4. 输出：决策(Buy/Sell/Hold) + 置信度 + 风险等级 + 分析报告

---

### 6. 自动化交易控制

**开关粒度**：
- 全局总开关
- 分类开关（长线/短线 × 买/卖/调仓）
- 限额控制（次数/金额/交易量）

**定投计划**：
- 频率：日/周/双周/月
- 策略：固定金额/价值平均/智能定投
- 标的搜索：集成 yfinance 真实标的选择
- 执行记录：完整的投入统计和下次执行预测

**告警机制**：
- 站内通知（必达）
- 邮件推送（可开关）
- Webhook（自定义端点）
- 触发条件：大额交易/单日亏损/风控拒绝

---

### 7. 定期分析调度

**Cron 表达式支持**：
- 12种常用预设（每分钟到美股收盘）
- 可视化编辑器 + 语法验证
- 美股特殊时段：开盘(21:30 CST)/收盘(04:00 CST)

**分析类型**：
- 市场概览
- 持仓分析
- 风险评估
- 再平衡建议
- 新闻汇总
- TradingAgents 深度分析

**输出管理**：
- 格式：Markdown/HTML/PDF/JSON
- 保留策略：默认 30 天
- 邮件推送：独立 SMTP 配置

---

## 🔧 配置体系

### 核心配置文件

| 文件 | 用途 | 热加载 |
|------|------|--------|
| `configs/account_dna.yaml` | 账户DNA、风控规则、交易限制 | 部分支持 |
| `configs/llm_providers.yaml` | LLM provider 密钥和参数 | 是 |
| `.env` | 数据库、Redis、敏感密钥 | 否（需重启） |

### 环境变量

```bash
# 数据库
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=ibkr_agent

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# IBKR
IBKR_GATEWAY_HOST=127.0.0.1
IBKR_GATEWAY_PORT=4002

# LLM API Keys
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...
ANTHROPIC_API_KEY=...
```

---

## 📈 监控指标

### 业务指标
- 今日/本月交易成本
- 任务成功率/失败率
- DNA 合规通过率
- 各账户类型收益分布

### 技术指标
- OpenBB API 响应时间
- TradingAgents 分析耗时
- Redis 连接状态
- 数据库查询性能

---

## 🛡️ 安全与审计

### 数据保护
- API Key：环境变量存储，不落盘
- 交易密码：加密存储（AES-256）
- 日志脱敏：敏感字段自动掩码

### 审计日志
- 所有交易操作完整记录
- DNA 合规检查报告存档
- 配置变更历史追踪
- 用户操作行为日志

---

## 🔄 版本兼容性

### 当前版本
- **Backend**: Python 3.11+
- **Database**: PostgreSQL 14+
- **Cache**: Redis 7+
- **Frontend**: Streamlit 1.28+

### 外部依赖
- **TradingAgents**: GitHub 最新版（源码安装）
- **OpenBB**: v4.x（PyPI）
- **IBKR API**: ib_async 2.1+
