# 用户全流程审计文档

## 📖 审计目标

从**真实用户视角**出发，审计 IBKR Daily Agent 的完整使用流程，确保：
- ✅ 易用性：新手能独立完成配置
- ✅ 可靠性：每个环节都有明确的反馈和错误处理
- ✅ 安全性：关键操作有多步确认
- ✅ 可追溯：所有操作有日志记录

---

## 🎯 用户角色画像

### 角色 1: 投资新手（第一次使用）
- **背景**：有 IBKR 账户，但从未过程序化交易
- **目标**：快速上手，安全地开始定投
- **痛点**：怕配错、怕下单错误、怕亏钱
- **需求**：清晰的引导、多重确认、实时反馈

### 角色 2: 经验投资者（有交易经验）
- **背景**：熟悉 IBKR，用过其他量化平台
- **目标**：高效配置策略，关注风控
- **痛点**：配置繁琐、缺少高级功能
- **需求**：灵活的配置、详细的数据、快速执行

### 角色 3: 专业交易员（机构用户）
- **背景**：专业交易团队，多账户管理
- **目标**：批量管理、严格风控、审计追溯
- **需求**：多账户支持、权限控制、完整日志

---

## 🚀 完整用户流程

### 阶段 1: 系统初始化（第一次启动）

#### 1.1 环境检查
```bash
# 用户操作
cd /home/coral/ibkr-daily-agent
./scripts/deploy.sh start

# 期望输出
✅ Docker 容器已启动
✅ PostgreSQL 已就绪 (port: 5432)
✅ Redis 已就绪 (port: 6379)
✅ Dashboard 已启动 (http://localhost:8501)
```

#### 1.2 访问 Dashboard
```
用户操作：
1. 浏览器访问 http://localhost:8501
2. 看到首页（IBKR Daily Agent Dashboard）

期望界面：
- 🟢 系统状态指示器（IBKR/OpenBB/TradingAgents）
- 📁 账户选择器
- 💰 关键指标卡片
- 📋 活跃限价单面板
```

#### 1.3 问题诊断
**如果看到 PostgreSQL 错误**：
```
可能原因：
1. Docker 容器未启动
2. 数据库迁移未执行
3. 配置文件错误

解决方案：
1. docker ps -a | grep ibkr_postgres
2. docker logs ibkr_postgres
3. .venv/bin/python -m apps.console.migrate_db
```

---

### 阶段 2: 账户绑定流程

#### 2.1 进入账户配置页面
```
用户操作：
1. 点击左侧菜单 ⚙️ 账户配置
2. 看到账户信息表单

期望界面：
- 账户 ID 输入框（默认：paper-001）
- 基础货币选择（默认：USD）
- 时区选择（默认：America/New_York）
- 模拟交易模式开关（默认：ON）
- IBKR Gateway 配置（Host/Port/Client ID）
```

#### 2.2 填写账户信息
**新手模式（推荐）**：
```
1. 账户 ID: 填写 IBKR 账户（如 DU123456）
2. 模拟交易模式：保持开启（新手先用模拟盘）
3. Gateway Host: 127.0.0.1（默认）
4. Gateway Port: 自动计算（Paper=4001, Live=4002）
5. Client ID: 1（默认）
6. 点击 💾 保存配置
```

**老手模式（实盘）**：
```
1. 模拟交易模式：关闭
2. 账户 ID: 填写真实账户（如 U123456）
3. Gateway Host: 172.19.208.1（WSL 场景）
4. Gateway Port: 4002（Live 账户）
5. 点击 💾 保存配置
```

#### 2.3 测试连接
```
用户操作：
1. 点击 🔗 测试连接 按钮
2. 等待连接结果

期望输出：
✅ 连接成功！发现账户：['DU123456']

失败场景：
❌ 连接失败：[Errno 111] Connection refused
原因：IB Gateway 未启动或端口错误
解决方案：
1. ./scripts/ibgateway-status.sh
2. 检查 Gateway 端口配置
3. WSL 用户需要使用 Windows 主机 IP
```

#### 2.4 验证绑定状态
```
用户操作：
1. 访问 🤖 自动交易控制 页面
2. 查看顶部状态栏

期望输出：
✅ 已绑定账户：DU123456
[🚨 一键撤单] [🔓 取消绑定]  （右上角）

如果未绑定：
⚠️ 未绑定交易账户
（自动交易开关禁用）
```

---

### 阶段 3: 数据源配置

#### 3.1 进入数据与模型配置
```
用户操作：
1. 点击 🧩 数据与模型配置
2. 看到 OpenBB Provider 配置

期望界面：
- OpenBB 启用开关（默认：ON）
- Provider 选择（yfinance/tiingo/polygon 等）
- API Key 输入框
- 缓存 TTL 设置（默认：300 秒）
```

#### 3.2 配置 OpenBB（可选）
**默认配置（推荐新手）**：
```
1. OpenBB 启用：ON
2. Provider: yfinance（免费，无需 API Key）
3. 缓存 TTL: 300 秒
4. 点击 🧪 测试 OpenBB 连接

期望输出：
✅ OpenBB 连接正常！SPY 最新价：$450.12
```

**高级配置（付费数据源）**：
```
1. Provider: polygon（需要付费订阅）
2. API Key: 输入 polygon API Key
3. 测试连接
4. 保存配置
```

#### 3.3 配置 TradingAgents（可选）
```
1. TradingAgents 启用：ON
2. 调用模式：本地导入 (Python)
3. LLM Provider: openai
4. API Key: 输入 OpenAI API Key
5. 超时：240 秒
6. 测试 TradingAgents

期望输出：
✅ 测试成功！决策：Buy, 置信度：85%
```

---

### 阶段 4: 账户 DNA 初始化

#### 4.1 当前问题
**现状**：
- ❌ 配置分散在 `.env` 和 `account_dna.yaml`
- ❌ 缺少流程化引导
- ❌ 新手不知道每个配置的含义

#### 4.2 改进建议：流程化问卷

**设计目标**：
- ✅ 交互式引导（非死板问卷）
- ✅ 智能推荐（根据用户类型）
- ✅ 定期回访（动态调整）

**问卷流程**：

```
第 1 步：投资目标
Q: 您的投资目标是什么？
  ○ 长期增值（持有周期 > 1 年）
  ○ 中期配置（持有周期 3-12 个月）
  ○ 短期交易（持有周期 < 3 个月）
  ○ 定投策略（定期定额投资）

第 2 步：风险承受能力
Q: 您能接受的最大回撤是多少？
  ○ 保守型（最大回撤 < 10%）
  ○ 稳健型（最大回撤 10-20%）
  ○ 进取型（最大回撤 20-30%）
  ○ 激进型（最大回撤 > 30%）

第 3 步：投资偏好
Q: 您偏好的投资方式？
  ☑️ 指数基金定投（SPY/QQQ）
  ☑️ 个股价值投资（AAPL/MSFT）
  ☐ 行业轮动
  ☐ 量化交易

第 4 步：交易频率
Q: 您希望的调仓频率？
  ○ 每月一次
  ○ 每季度一次
  ○ 每半年一次
  ○ 根据市场信号（AI 决策）

第 5 步：确认配置
根据以上回答，系统推荐配置：
- 账户类型：长线账户 + 定投计划
- 投资标的：SPY(40%) + QQQ(30%) + AAPL(30%)
- 调仓频率：每季度
- 风险控制：Beta ≤ 0.8
- 预期年化：8-12%

是否接受此配置？
  ○ 接受并使用
  ○ 手动调整
```

#### 4.3 实现建议

**位置**：Dashboard 首页 → "📋 创建投资计划" 按钮

**技术实现**：
```python
# services/dashboard/pages/0_新手引导.py
st.title("🎯 投资计划向导")

# 步骤 1: 投资目标
goal = st.radio(
    "您的投资目标是什么？",
    ["长期增值", "中期配置", "短期交易", "定投策略"]
)

# 步骤 2: 风险承受
risk = st.slider(
    "您能接受的最大回撤是多少？",
    min_value=5,
    max_value=50,
    value=20,
    step=5
)

# 智能推荐配置
if goal == "长期增值" and risk <= 15:
    recommendation = {
        "type": "long_term",
        "allocation": {"SPY": 0.6, "QQQ": 0.3, "BND": 0.1},
        "rebalance": "quarterly",
        "max_beta": 0.8
    }
```

---

### 阶段 5: 下单前预分析

#### 5.1 当前实现
**限价单逻辑**（已实现）：
```python
# 自动计算限价
limit_price = current_price * (1 + max_slippage_pct / 100)
# 示例：当前价$100, 滑点 2% → 限价$102
```

**预检查**（TODO）：
```python
# what-if 订单评估
order_state = ib.whatIfOrderAsync(contract, order)
if orderState.commission > threshold:
    reject_order()
```

#### 5.2 改进建议

**下单前检查清单**：
```
1. 账户余额检查
   - 可用资金是否足够？
   - 保证金是否满足要求？

2. 持仓集中度检查
   - 单一个股占比是否超阈值？
   - 行业集中度是否过高？

3. 风险控制检查
   - Beta 是否在允许范围内？
   - 是否触及止损线？

4. 市场环境检查
   - 是否在交易时段内？
   - VIX 是否异常（> 30）？
   - 是否有重大事件（财报/美联储）？

5. 订单合理性检查
   - 限价单价格是否偏离市场价过大？
   - 订单金额是否超过单笔限额？
```

**实现建议**：
```python
# libs/execution/pre_trade_check.py

def pre_trade_check(symbol, quantity, side, config):
    checks = {
        "balance": check_account_balance(quantity, side),
        "concentration": check_position_concentration(symbol),
        "risk": check_risk_limits(symbol),
        "market": check_market_conditions(),
        "order": check_order_reasonableness(quantity, side),
    }
    
    passed = all(checks.values())
    
    if not passed:
        failed_checks = [k for k, v in checks.items() if not v]
        return {
            "passed": False,
            "reason": f"未通过检查：{', '.join(failed_checks)}",
            "details": checks
        }
    
    return {
        "passed": True,
        "message": "✅ 所有检查通过",
        "details": checks
    }
```

---

### 阶段 6: 下单后审计

#### 6.1 当前实现
**执行记录**（已实现）：
```python
# libs/rebalancer/auto_invest_engine.py
def _record_successful_execution(plan, result):
    # 记录到数据库
    db_repo.insert_execution_record(...)
```

**成交信息**：
```python
# 获取成交详情
fill_info = self._get_fill_info(order_id)
# filled_shares, filled_price, filled_amount
```

#### 6.2 改进建议

**审计维度**：
```
1. 执行质量审计
   - 实际成交价 vs 限价
   - 滑点分析（预期 vs 实际）
   - 成交时间分析

2. 合规性审计
   - 是否符合账户 DNA 约束？
   - 是否超出风险限额？
   - 是否有异常交易行为？

3. 绩效归因
   - 该笔交易对组合的贡献
   - Beta 暴露变化
   - 风险调整后收益

4. 日志追溯
   - 决策依据（TradingAgents 分析）
   - 执行参数（订单类型、价格、数量）
   - 市场环境（VIX、大盘走势）
```

**审计报表**：
```python
# services/dashboard/pages/7_交易审计.py
st.title("📊 交易审计")

# 选择审计期间
start_date, end_date = st.date_input("审计期间", [])

# 关键指标
col1, col2, col3 = st.columns(3)
with col1:
    st.metric("总交易次数", total_trades)
with col2:
    st.metric("平均滑点", avg_slippage)
with col3:
    st.metric("合规率", compliance_rate)

# 交易明细
st.dataframe(trade_details)

# 问题交易
if has_anomalies:
    st.warning(f"发现 {anomaly_count} 笔异常交易")
```

---

## 🔐 安全功能审计

### 功能 1: 一键撤单 ✅

**测试场景**：
```
前置条件：
- 账户已绑定
- 有 3 个未完成限价单

用户操作：
1. 访问 🤖 自动交易控制
2. 点击右上角 🚨 一键撤单
3. 输入确认码：CANCEL_ORDERS
4. 点击 ✅ 确认取消所有挂单

期望结果：
✅ 已成功取消 3/3 个挂单
- 订单状态变为 Cancelled
- Dashboard 活跃限价单面板清空
```

**边界测试**：
```
场景 1: 没有未完成订单
期望：ℹ️ 当前没有未完成的订单

场景 2: 部分订单取消失败
期望：⚠️ 1 个订单取消失败：AAPL - Order already cancelled

场景 3: IBKR 连接断开
期望：❌ 撤单失败：未连接到 IBKR Gateway/TWS
```

---

### 功能 2: 取消绑定 ✅

**测试场景**：
```
前置条件：
- 账户已绑定（DU123456）

用户操作：
1. 访问 🤖 自动交易控制
2. 点击右上角 🔓 取消绑定
3. 输入确认码：UNBIND
4. 点击 🔓 确认取消绑定

期望结果：
✅ 账户绑定已取消
- .env 中 IBKR_ACCOUNT_ID 被清除
- 页面刷新后显示"未绑定账户"
- 自动交易开关禁用
```

**边界测试**：
```
场景 1: .env 文件不存在
期望：❌ .env 文件不存在

场景 2: .env 文件无写权限
期望：❌ 取消绑定失败：[Errno 13] Permission denied

场景 3: 取消后立即访问持仓页面
期望：⚠️ 请先绑定账户
```

---

## 📋 审计总结

### ✅ 已实现功能
1. ✅ 账户绑定/取消绑定
2. ✅ 一键撤单（多步确认）
3. ✅ 限价单逻辑（智能滑点控制）
4. ✅ 配置统一化（.env 为权威源）
5. ✅ 多步确认机制

### ⚠️ 待改进功能
1. ⚠️ 流程化新手引导（问卷）
2. ⚠️ 下单前预检查（what-if 评估）
3. ⚠️ 交易后审计报表
4. ⚠️ 定期回访机制

### 🎯 优先级建议
```
P0（紧急）：
- 下单前预检查（风控核心）
- 交易后审计（合规要求）

P1（重要）：
- 新手引导问卷（易用性）
- 定期回访（用户留存）

P2（优化）：
- 多账户管理（专业用户）
- 权限控制（团队使用）
```

---

**最后更新**: 2026-03-06  
**版本**: v0.2.4 (用户流程审计)
