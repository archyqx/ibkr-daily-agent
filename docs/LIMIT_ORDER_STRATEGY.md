# 限价单策略说明

## 📖 策略切换说明

**版本**: v0.2.3 (2026-03-06)

**变更**：自动交易从市价单（MKT）切换到智能限价单（LIMIT）

---

## 🎯 为什么切换到限价单？

### 市价单的问题
- ❌ **滑点不可控**：自动交易执行时价格可能大幅偏离预期
- ❌ **无价格保护**：极端行情下可能以极不利价格成交
- ❌ **不适合定投**：定投追求长期平均成本，不追求立即成交

### 限价单的优势
- ✅ **价格确定性**：保证成交价格不劣于限价
- ✅ **滑点控制**：可以设置合理的滑点容忍度（默认 2%）
- ✅ **适合定投**：不追求立即成交，可以等待合适价格

---

## 💡 智能限价单逻辑

### 限价计算公式
```python
# 买入限价 = 当前价 × (1 + 滑点容忍度)
limit_price_buy = current_price * (1 + max_slippage_pct / 100)

# 卖出限价 = 当前价 × (1 - 滑点容忍度)
limit_price_sell = current_price * (1 - max_slippage_pct / 100)
```

### 默认配置
```python
# libs/rebalancer/auto_invest_engine.py
@dataclass
class ExecutionConfig:
    order_type: OrderType = OrderType.LIMIT  # 默认限价单
    max_slippage_pct: float = 2.0  # 最大滑点容忍度 2%
    time_in_force: TimeInForce = TimeInForce.DAY  # 当日有效
```

### 示例
```
当前价格：$100.00
滑点容忍度：2%

买入限价 = $100.00 × (1 + 0.02) = $102.00
卖出限价 = $100.00 × (1 - 0.02) = $98.00

结果：
- 买入成交价 ≤ $102.00（可能更好）
- 卖出成交价 ≥ $98.00（可能更好）
```

---

## 🔧 配置选项

### 1. 订单类型
```python
OrderType.LIMIT   # 限价单（推荐，默认）
OrderType.MARKET  # 市价单（不推荐，除非必须立即成交）
```

### 2. 滑点容忍度
```python
max_slippage_pct = 1.0  # 保守：1% 滑点
max_slippage_pct = 2.0  # 标准：2% 滑点（默认）
max_slippage_pct = 5.0  # 激进：5% 滑点（高波动标的）
```

### 3. 订单有效期
```python
TimeInForce.DAY  # 当日有效（默认）
TimeInForce.GTC  # 撤单前有效（Good Till Cancelled）
```

---

## 📊 适用场景

### 限价单适合
- ✅ **定投策略**：不追求立即成交，可以等待合适价格
- ✅ **大额交易**：避免市价单冲击成本
- ✅ **低流动性标的**：点差大，需要价格保护
- ✅ **波动大的市场**：防止极端行情下的不利成交

### 市价单适合（慎用）
- ⚠️ **紧急止损**：必须立即离场
- ⚠️ **突破交易**：追求速度优先于价格
- ⚠️ **高流动性时段**：点差极小，滑点风险低

---

## 🛡️ 风险控制

### 一键撤单功能（紧急风控）

**场景**：市场突变或策略调整时，快速取消所有未完成挂单

**功能位置**：`🤖 自动交易控制` 页面 → 右上角 `🚨 一键撤单`

**操作流程**：
1. 点击 `🚨 一键撤单` 按钮
2. 输入确认码 `CANCEL_ORDERS`
3. 点击 `✅ 确认取消所有挂单`
4. 系统调用 IBKR API 取消所有 Open Orders

**影响范围**：
- ✅ 取消所有限价单（Limit Orders）
- ✅ 取消所有市价单（Market Orders）
- ✅ 取消所有条件单（Stop Orders）
- ✅ 已成交订单不受影响
- ✅ 持仓不受影响

**实现代码**（TODO）：
```python
# services/dashboard/pages/5_自动交易.py
adapter = IBKRAdapter(...)
adapter.connect()

# 获取所有未完成订单
orders = adapter._ib.openOrders()

# 逐个取消
for order in orders:
    adapter._ib.cancelOrder(order)

adapter.disconnect()
st.success("✅ 已取消所有挂单")
```

---

### 2. 下单前检查
```python
# what-if 订单评估（未来实现）
order_state = ib.whatIfOrderAsync(contract, order)
if orderState.commission > threshold:
    reject_order()
```

### 2. 滑点上限
```python
# 超阈值不追单
if current_price > limit_price * (1 + buffer):
    cancel_and_reprice()
```

### 3. 时段控制
```python
# 默认不在盘前盘后交易
outsideRth = False
```

### 4. 节流控制
```python
# 限制撤改单频率，避免 OER（Order Efficiency Ratio）问题
rate_limit_orders_per_second = 1
```

---

## 📝 代码实现

### 核心逻辑
```python
# libs/rebalancer/auto_invest_engine.py

def _execute_single_order(self, plan: InvestPlan) -> ExecutionResult:
    # 1. 获取当前价格
    current_price = self._get_current_price(plan.symbol)
    
    # 2. 计算股数
    target_shares = self._calculate_shares(plan.amount_usd, current_price)
    
    # 3. 计算限价（限价单 = 当前价 × (1 + 滑点容忍度)）
    limit_price = None
    if self.config.order_type == OrderType.LIMIT:
        limit_price = current_price * (1 + self.config.max_slippage_pct / 100)
    
    # 4. 下单
    order_result = self._place_order(
        symbol=plan.symbol,
        quantity=target_shares,
        order_type=self.config.order_type,
        limit_price=limit_price,
    )
```

### IBKR Adapter
```python
# libs/broker/ibkr_adapter.py

def place_order(
    self,
    symbol: str,
    side: str,
    quantity: float,
    order_type: str = "MKT",
    limit_price: float | None = None,
    tif: str = "DAY",
) -> OrderSnapshot:
    order = Order()
    order.action = side.upper()
    order.orderType = order_type
    order.totalQuantity = quantity
    order.tif = tif
    
    # 限价单设置限价
    if order_type == "LMT" and limit_price:
        order.lmtPrice = limit_price
    
    trade = self._ib.placeOrder(contract, order)
    return OrderSnapshot(...)
```

---

## 🧪 验证清单

### 1. 配置验证
```bash
# 检查默认配置
.venv/bin/python -c "
from libs.rebalancer.auto_invest_engine import ExecutionConfig, OrderType
config = ExecutionConfig()
print(f'订单类型：{config.order_type}')  # 应为 LIMIT
print(f'滑点容忍度：{config.max_slippage_pct}%')  # 应为 2.0
"
```

### 2. 日志验证
```bash
# 查看执行日志，应看到限价单信息
tail -f out/auto_invest.log | grep "限价单已提交"
# 示例输出：
# 限价单已提交：12345 - AAPL 10股 @ 限价$152.30
```

### 3. 成交验证
```bash
# 检查实际成交价格是否优于限价
# 限价单保证：成交价 ≤ 限价（买入）或 ≥ 限价（卖出）
```

---

## 📚 参考资料

- [IBKR 订单类型官方文档](https://www.interactivebrokers.com/campus/ibkr-api-page/order-types/)
- [ib_async 源码 - LimitOrder](https://github.com/ib-api-reloaded/ib_async/blob/ab629f34c1823ea4c1542f32f07377208a86bdfd/ib_async/order.py#L186-L202)
- [ib_async 源码 - whatIfOrder](https://github.com/ib-api-reloaded/ib_async/blob/ab629f34c1823ea4c1542f32f07377208a86bdfd/ib_async/ib.py#L2204-L2212)

---

**最后更新**: 2026-03-06  
**版本**: v0.2.3 (限价单策略)
