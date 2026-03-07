# 调仓阈值详解

## 📖 核心概念

### 相对比例 vs 绝对比例

**绝对比例（❌ 错误）**：
```
TLT 目标仓位：6%
调仓阈值：±5%（总资产的 5%）
下限：6% - 5% = 1%
上限：6% + 5% = 11%

问题：TLT 从 6% 涨到 11% 才触发调仓，波动太大！
```

**相对比例（✅ 正确）**：
```
TLT 目标仓位：6%
调仓阈值：±5%（该仓位的 5%）
下限：6% × (1 - 5%) = 5.7%
上限：6% × (1 + 5%) = 6.3%

优势：TLT 偏离 6% 的±5% 就触发，更敏感！
```

---

## 🎯 计算公式

### 调仓阈值

```python
# 下限 = 目标仓位 × (1 - 阈值%)
lower_bound = target_weight × (1 - threshold_pct / 100)

# 上限 = 目标仓位 × (1 + 阈值%)
upper_bound = target_weight × (1 + threshold_pct / 100)

# 偏离百分比 = (当前仓位 - 目标仓位) / 目标仓位 × 100%
deviation_pct = (current_weight - target_weight) / target_weight × 100%
```

### 触发条件

```python
# 调仓触发
if current_weight < lower_bound or current_weight > upper_bound:
    trigger_rebalance()

# 告警触发
if abs(deviation_pct) >= alert_threshold_pct:
    trigger_alert()
```

---

## 📊 实际示例

### 示例 1: TLT 仓位偏离

**配置**：
- TLT 目标仓位：6%
- 调仓阈值：±5%
- 告警阈值：±3.5%

**计算**：
```
下限 = 6% × (1 - 5%) = 5.7%
上限 = 6% × (1 + 5%) = 6.3%
```

**场景 A**: TLT 当前 6.5%
```
偏离 = (6.5% - 6%) / 6% = 8.33%
6.5% > 6.3% → 触发调仓 ✅
8.33% > 3.5% → 触发告警 ✅
操作：卖出 TLT 至 6%
```

**场景 B**: TLT 当前 5.8%
```
偏离 = (5.8% - 6%) / 6% = -3.33%
5.8% 在 5.7%-6.3% 之间 → 不触发调仓 ❌
|-3.33%| < 3.5% → 不触发告警 ❌
操作：保持观望
```

**场景 C**: TLT 当前 5.5%
```
偏离 = (5.5% - 6%) / 6% = -8.33%
5.5% < 5.7% → 触发调仓 ✅
|-8.33%| > 3.5% → 触发告警 ✅
操作：买入 TLT 至 6%
```

---

### 示例 2: 多资产组合

**配置**：
```yaml
accounts:
  主账户:
    asset_allocation:
      stock_target:
        SPY: 0.15    # 15%
        QQQ: 0.09    # 9%
        VTI: 0.06    # 6%
      bond_target:
        BND: 0.14    # 14%
        TLT: 0.06    # 6%
      cash_target: 0.1  # 10%
    rebalance:
      threshold_pct: 5      # ±5% 调仓
      alert_threshold_pct: 3.5  # ±3.5% 告警
```

**当前持仓**：
```
SPY: 16%  (目标 15%)
QQQ: 9%   (目标 9%)
VTI: 6%   (目标 6%)
BND: 14%  (目标 14%)
TLT: 6.5% (目标 6%)
CASH: 10% (目标 10%)
```

**检查结果**：

| 标的 | 目标 | 当前 | 下限 | 上限 | 偏离 | 调仓 | 告警 |
|------|------|------|------|------|------|------|------|
| SPY | 15% | 16% | 14.25% | 15.75% | +6.67% | ✅ | ✅ |
| QQQ | 9% | 9% | 8.55% | 9.45% | 0% | ❌ | ❌ |
| VTI | 6% | 6% | 5.7% | 6.3% | 0% | ❌ | ❌ |
| BND | 14% | 14% | 13.3% | 14.7% | 0% | ❌ | ❌ |
| TLT | 6% | 6.5% | 5.7% | 6.3% | +8.33% | ✅ | ✅ |
| CASH | 10% | 10% | 9.5% | 10.5% | 0% | ❌ | ❌ |

**调仓建议**：
1. **SPY**: 卖出 1%（从 16% 降至 15%）
2. **TLT**: 卖出 0.5%（从 6.5% 降至 6%）

---

## 🔧 配置说明

### 配置文件结构

```yaml
accounts:
  主账户:
    rebalance:
      # 调仓类型
      threshold_type: "relative"  # relative=相对比例，absolute=绝对比例
      
      # 调仓阈值（相对比例）
      threshold_pct: 5  # ±5%
      
      # 告警阈值（相对比例）
      alert_threshold_pct: 3.5  # ±3.5%
      
      # 说明
      description: "各标的仓位偏离目标值±5% 时触发（相对比例）"
```

### 阈值推荐值

| 投资风格 | 调仓阈值 | 告警阈值 | 说明 |
|----------|----------|----------|------|
| 保守型 | ±3% | ±2% | 频繁微调 |
| 稳健型 | ±5% | ±3.5% | 平衡（推荐） |
| 进取型 | ±8% | ±5% | 减少交易频率 |
| 长期型 | ±10% | ±7% | 最少调仓 |

---

## 💡 实现代码

### 调仓阈值计算模块

**文件**: `libs/rebalancer/rebalance_threshold.py`

**核心函数**:
```python
from libs.rebalancer.rebalance_threshold import (
    calculate_relative_threshold,  # 单个标的阈值计算
    check_portfolio_rebalance,     # 组合调仓检查
    generate_rebalance_suggestions # 生成调仓建议
)

# 示例：检查单个标的
result = calculate_relative_threshold(
    symbol='TLT',
    target_weight=0.06,
    current_weight=0.065,
    threshold_pct=5.0,
    alert_threshold_pct=3.5,
)

print(f"偏离：{result.deviation_pct:.2f}%")
print(f"触发调仓：{result.is_triggered}")

# 示例：检查整个组合
holdings = {"SPY": 0.16, "QQQ": 0.09, "TLT": 0.065}
targets = {"SPY": 0.15, "QQQ": 0.09, "TLT": 0.06}

results = check_portfolio_rebalance(
    holdings=holdings,
    targets=targets,
    threshold_pct=5.0,
    alert_threshold_pct=3.5,
)

# 生成调仓建议
suggestions = generate_rebalance_suggestions(results)
for sug in suggestions:
    print(f"{sug['symbol']}: {sug['action']} - {sug['reason']}")
```

---

## 📈 调仓流程

```
1. 定期扫描持仓（每日/每周）
   ↓
2. 计算各标的偏离百分比
   ↓
3. 检查是否触发告警（±3.5%）
   → 发送告警通知
   ↓
4. 检查是否触发调仓（±5%）
   → 生成调仓建议
   ↓
5. 执行调仓（自动/手动确认）
   ↓
6. 记录调仓日志
```

---

## ⚠️ 注意事项

### 1. 现金仓位处理
- 现金仓位通常不参与调仓阈值计算
- 但可用于调仓资金来源

### 2. 交易成本考虑
- 调仓阈值应大于交易成本
- 示例：交易成本 0.1%，阈值至少±1%

### 3. 税收影响
- 频繁调仓可能产生资本利得税
- 建议阈值≥±5% 以减少税务影响

### 4. 市场波动
- 高波动市场可适当放宽阈值
- 低波动市场可收紧阈值

---

## 🔗 相关文档

- `docs/NEW_FEATURES_SUMMARY.md` - 新功能总结
- `docs/audit/NEW_FEATURES_TEST_REPORT.md` - 测试报告
- `services/dashboard/pages/0_新手引导.py` - 新手问卷实现
- `libs/rebalancer/rebalance_threshold.py` - 调仓阈值计算模块

---

**最后更新**: 2026-03-07  
**版本**: v0.3.1 (相对比例调仓阈值)
