# 交易前审核审计功能详解

## 📖 功能概述

本系统已实现完整的交易前审核审计功能，包括：

1. **DNA 合规检查** - 检查订单是否符合账户 DNA 限制
2. **预交易门控** - 多项风控检查
3. **TradingAgents 分析** - AI 决策与胜率计算
4. **补仓限制** - 区分小票/大票/指数的补仓规则

---

## 🎯 核心功能实现

### 功能 1: DNA 合规检查

**文件**: `libs/execution/dna_compliance.py`

**检查项**：
- ✅ 账户类型限制（长线/短线/未知账户）
- ✅ 总暴露限制（max_gross_exposure_pct）
- ✅ 净暴露限制（max_net_exposure_pct）
- ✅ 单一个股限制（max_single_position_pct）
- ✅ 现金比率限制
- ✅ 财报窗口期检查

**使用示例**：
```python
from libs.execution.dna_compliance import get_dna_compliance_service

service = get_dna_compliance_service()
result = service.check_order(
    order_id="order_123",
    symbol="AAPL",
    side="buy",
    quantity=100,
    price=150.0,
    account_id="DU123456",
    current_positions=[...],
    current_cash=50000,
    nav=100000,
)

if result.passed:
    print("✅ 合规检查通过")
else:
    print(f"❌ 违规：{result.dna_violations}")
```

**返回结果**：
```python
ComplianceCheckResult(
    order_id="order_123",
    symbol="AAPL",
    passed=True,
    hard_blocks=[],
    soft_blocks=[],
    warnings=[],
    dna_violations=[],
    recommendation="allow",
    confidence=0.95,
)
```

---

### 功能 2: 预交易门控检查

**文件**: `libs/policy/gates.py`

**检查函数**：

| 函数名 | 检查项 | 阻断类型 |
|--------|--------|----------|
| `cash_ratio_below_min` | 现金比率低于最低限制 | Hard Block |
| `exceeds_max_single_position` | 超过单一个股限制 | Hard Block |
| `risk_mode_disallow_new_positions` | 风险模式禁止新开仓 | Hard Block |
| `chase_high_detector` | 追高检测 | Soft Block |
| `falling_knife_detector` | 接飞刀检测 | Soft Block |
| `check_gross_exposure` | 总暴露超限 | Hard Block |
| `check_net_exposure` | 净暴露超限 | Hard Block |
| `earnings_within_days` | 财报窗口期 | Requires Ack |

**检查逻辑**：
```python
from libs.policy.gates import run_pretrade_gate, TradeProposal, PortfolioSnapshot

proposal = TradeProposal(
    symbol="AAPL",
    side="buy",
    size_type="portfolio_pct",
    size_value=5.0,  # 5% 仓位
    limit_price=150.0,
    thesis="价值投资",
    invalidation="基本面恶化",
    time_horizon_days=30,
)

snapshot = PortfolioSnapshot(
    nav=100000,
    cash=20000,
    positions=[...],
    mode="normal",
)

result = run_pretrade_gate(policy, proposal, snapshot)
print(f"允许交易：{result.allowed}")
print(f"阻断原因：{result.hard_blocks}")
```

---

### 功能 3: TradingAgents 分析

**文件**: `libs/tradingagents_adapter/analyzer.py`

**功能**：
- ✅ AI 决策（buy/sell/hold）
- ✅ 置信度（胜率）
- ✅ 详细分析报告
- ✅ 风险等级评估

**使用示例**：
```python
from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer

analyzer = TradingAgentsAnalyzer(llm_provider="openai")
result = analyzer.analyze(ticker="AAPL", date="2026-03-07")

print(f"决策：{result.decision}")
print(f"置信度（胜率）：{result.confidence:.2%}")
print(f"分析报告：{result.analysis_report}")
print(f"风险等级：{result.risk_level}")
```

**返回结果**：
```python
AnalysisResult(
    ticker="AAPL",
    date="2026-03-07",
    decision="buy",
    confidence=0.75,  # 75% 胜率
    analysis_report="详细分析报告...",
    risk_level="medium",
)
```

---

### 功能 4: 补仓限制（需完善）

**当前状态**：部分实现

**建议配置结构**：
```yaml
accounts:
  主账户:
    position_rules:
      # 补仓限制
      restock_rules:
        # 小票（市值<100 亿）
        small_cap:
          min_interval_days: 7  # 最小补仓间隔
          min_decline_pct: 5    # 最小跌幅触发补仓
          max_additions_per_month: 2  # 每月最多加仓次数
        # 大票（市值 100-1000 亿）
        large_cap:
          min_interval_days: 3
          min_decline_pct: 3
          max_additions_per_month: 4
        # 指数基金
        index_fund:
          min_interval_days: 1
          min_decline_pct: 2
          max_additions_per_month: 8
```

**实现位置**：`libs/policy/gates.py` - 需新增检查函数

---

## 📊 Dashboard 展示位置

### 当前缺失的 UI

1. **交易前审核结果展示**
   - 入口：Dashboard → 📊 交易审计 → 交易前审核
   - 展示：合规检查结果、门控检查结果

2. **TradingAgents 分析展示**
   - 入口：Dashboard → 📈 持仓分析 → AI 分析
   - 展示：决策、胜率、分析报告

3. **补仓限制配置**
   - 入口：Dashboard → ⚙️ 账户配置 → 持仓规则
   - 展示：小票/大票/指数的补仓规则

---

## 🔍 审计流程

```
交易意图产生
    ↓
1. TradingAgents 分析
   - 生成决策（buy/sell/hold）
   - 计算胜率（置信度）
   - 输出分析报告
    ↓
2. DNA 合规检查
   - 账户类型限制
   - 暴露限制
   - 持仓限制
    ↓
3. 预交易门控
   - 现金比率
   - 财报窗口
   - 追高/接飞刀检测
    ↓
4. 输出结果
   - ✅ 允许交易
   - ❌ 阻断交易（显示原因）
   - ⚠️ 需要确认（软阻断）
    ↓
5. 执行交易（如果通过）
    ↓
6. 交易后审计
   - 滑点分析
   - 合规检查
   - 评分记录
```

---

## 📋 检查报告示例

### DNA 合规检查报告
```json
{
  "order_id": "order_123",
  "symbol": "AAPL",
  "side": "buy",
  "quantity": 100,
  "price": 150.0,
  "passed": true,
  "hard_blocks": [],
  "soft_blocks": [],
  "warnings": ["接近单一个股限制（当前 7.5%/8%）"],
  "dna_violations": [],
  "recommendation": "allow",
  "confidence": 0.95,
  "pre_trade_snapshot": {
    "nav": 100000,
    "cash": 20000,
    "positions": [...]
  },
  "post_trade_estimate": {
    "new_cash": 5000,
    "new_position_pct": 7.5
  }
}
```

### TradingAgents 分析报告
```json
{
  "ticker": "AAPL",
  "date": "2026-03-07",
  "decision": "buy",
  "confidence": 0.75,
  "analysis_report": "## 分析摘要\n\n基本面：强劲\n技术面：突破关键阻力位\n资金面：北向资金持续流入\n\n## 风险提示\n- 财报即将公布\n- 行业竞争加剧",
  "risk_level": "medium",
  "win_rate": "75%",
  "expected_return": "12%",
  "stop_loss": "135.00",
  "take_profit": "170.00"
}
```

---

## 🚀 后续完善计划

### P0（紧急）
- [ ] Dashboard 添加"交易前审核"页面
- [ ] 展示 DNA 合规检查结果
- [ ] 展示 TradingAgents 分析（含胜率）

### P1（重要）
- [ ] 实现补仓限制配置（区分小票/大票/指数）
- [ ] 添加频繁加仓检测
- [ ] 在交易审计页面展示历史审核记录

### P2（优化）
- [ ] 集成真实财报日历数据
- [ ] 优化追高/接飞刀检测算法
- [ ] 添加审核结果导出功能

---

**最后更新**: 2026-03-07  
**版本**: v0.3.2  
**实现状态**: 核心功能已实现，Dashboard 展示待完善
