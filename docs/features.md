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

**功能描述**：集成 TradingAgents 多代理金融分析框架。

**关键特性**：
- **多代理协作**：Fundamental/Technical/Sentiment Analysts + Bull/Bear Researchers
- **决策输出**：Buy/Sell/Hold + 置信度 + 完整分析报告
- **多 LLM Provider**：支持 OpenAI/Gemini/Claude/Local
- **结果持久化**：分析结果存入 PostgreSQL，支持历史回溯
- **任务追踪**：Redis 实时追踪分析进度

**配置位置**：`configs/account_dna.yaml`
```yaml
tradingagents:
  enabled: true
  llm_provider: openai
  model_hint: ''
  timeout_seconds: 240
```

---

### 5.5 Evidence Pack Builder（证据包构建器）

**功能描述**：结构化证据链系统，将分散的数据源统一打包为可追溯的证据包。

**关键特性**：
- **三级证据分层**：
  - **Tier 0（客观事实）**：价格、持仓、财务数据 — 来自 IBKR/OpenBB，可验证
  - **Tier 1（计算指标）**：RSI、MACD、布林带、均线 — 本地计算，基于规则
  - **Tier 2（主观判断）**：AI 分析、新闻情绪 — 来自 TradingAgents，含置信度
- **多源数据整合**：IBKR 真实持仓 + OpenBB 行情 + TradingAgents AI 分析
- **可追溯性**：每个证据项包含来源、时间戳、置信度、元数据
- **过期策略**：自动检查证据时效性（默认 1 小时）

**技术实现**：
- Schemas：`libs/schemas/evidence_pack.py`
- Builder：`libs/evidence/pack_builder.py`
- 测试：`tests/unit/test_evidence_pack.py`

**使用示例**：
```python
from libs.evidence import EvidencePackBuilder

builder = EvidencePackBuilder()
pack = await builder.build(
    symbol="AAPL",
    include_tier0=True,  # 价格 + 持仓
    include_tier1=True,  # 技术指标
    include_tier2=True,  # AI 分析
)

# 获取各层证据
price = pack.get_latest_price()  # 最新价格
position = pack.get_user_position()  # 用户持仓
rsi = [i for i in pack.get_tier1_metrics() if i.item_type == "rsi"][0]
```

---

### 5.6 Decision Synthesizer（决策合成引擎）

**功能描述**：基于 Evidence Pack 合成最终投资建议，展示多 Agent 结论并给出可操作建议。

**关键特性**：
- **多 Agent 意见展示**：分别列出 Fundamental/Technical/Sentiment Analyst 的意见
- **共识强度评估**：Strong / Moderate / Weak / Divided
- **技术指标分析**：RSI、MACD、布林带、MA20/50/200 信号汇总
- **多空因素对比**：清晰列出看涨/看跌/中性因素及其权重
- **结合用户持仓**：根据现有仓位给出具体操作建议（加仓/减仓/持有）
- **风险等级评估**：Low / Medium / High

**输出示例**：
```
最终决策：BUY
置信度：85%
共识强度：Strong
风险等级：Medium

操作建议：建议买入增持（当前仓位 25.0%）。置信度 85%，可考虑加仓至目标仓位。

多 Agent 意见：
- fundamental_analyst: BUY (90%)
- technical_analyst: BUY (85%)
- sentiment_analyst: HOLD (60%)

技术指标：
- RSI(14): 65.00 (neutral)
- MACD: 0.52 (bullish)
- MA20: $170.00 (above)

看涨因素：
- fundamental_analyst 建议买入 (权重 0.27)
- MACD 看涨信号 (权重 0.25)

看跌因素：
- sentiment_analyst 建议持有 (权重 0.12)
```

**技术实现**：
- Schemas：`libs/schemas/evidence_pack.py:SynthesisResult`
- Synthesizer：`libs/evidence/synthesizer.py`
- Dashboard 集成：`services/dashboard/pages/2_持仓分析.py`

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
