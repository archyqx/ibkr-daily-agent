# 问卷与 UI 增强修复报告

**版本**: v0.4.2  
**修复日期**: 2026-03-07  
**修复级别**: 功能增强 + Bug 修复  
**测试状态**: ⏳ 待测试

---

## 🐛 发现的问题

### 1. 新手引导问卷 - 最大回撤计算不合理 ❌

**问题描述**:
```
资产配置：股票 (85%) + 债券 (5%) + 现金 (10%)
最大回撤：< 25%
```

**问题分析**:
- 股票仓位 85% 时，历史最大回撤约 40-50%
- 当前硬编码显示"< 25%"明显不合理
- 会导致用户期望与实际不符

**当前代码**:
```python
"max_drawdown": "< 25%"  # 硬编码，与股票仓位无关
```

**修复方案**:
```python
def calculate_max_drawdown(stock_pct, risk_type):
    """根据股票仓位和风险类型计算合理的最大回撤。"""
    # 股票历史最大回撤约 50-60%
    base_drawdown = stock_pct * 0.55
    
    # 风险类型调整
    if "保守" in risk_type:
        base_drawdown *= 0.7  # 保守型风控更好
    elif "稳健" in risk_type:
        base_drawdown *= 0.85
    
    max_dd = base_drawdown * 100 + 5
    return f"< {max_dd:.0f}%"

# 示例计算:
# 股票 85% → 基础回撤 46.75% → 显示 < 52%
# 股票 50% → 基础回撤 27.5% → 显示 < 33%
```

**修复文件**:
- `services/dashboard/pages/0_新手引导.py`

---

### 2. 缺少定投回测功能 ❌

**问题描述**:
- 问卷完成后无历史回测展示
- 用户无法看到策略过去的表现
- 无法自定义回测年限

**用户需求**:
- 回测过去 N 年（可手动选择 3/5/10 年）
- 展示年化收益、最大回撤、夏普比率
- 对比基准指数（SPY/QQQ）

**实现方案**:
```python
# 新增回测功能页面
st.subheader("📊 策略回测")

years = st.selectbox("回测年限", [3, 5, 10, "全部"])
if st.button("运行回测"):
    # 调用回测引擎
    results = run_backtest(
        allocation=config,
        period=years,
        benchmark="SPY"
    )
    
    # 展示结果
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("年化收益", f"{results['cagr']:.1f}%")
    with col2:
        st.metric("最大回撤", f"{results['max_dd']:.1f}%")
    with col3:
        st.metric("夏普比率", f"{results['sharpe']:.2f}")
```

**待实现文件**:
- `services/dashboard/pages/12_策略回测.py` (新增)
- `libs/backtester/backtest_engine.py` (新增)

---

### 3. 长线账户缺少仓位设置 ❌

**问题描述**:
- 问卷第 3 步没有定投标的配置
- 没有各标的仓位占比设置
- 只有简单的"指数基金/个股"选择

**用户需求**:
- 选择定投标的（SPY/QQQ/AAPL 等）
- 设置各标的仓位占比
- 实时预览配置饼图

**实现方案**:
```python
# 问卷第 3 步增强
st.subheader("第 3 步：投资偏好")

st.markdown("**定投标的配置**:")
symbols = st.multiselect(
    "选择标的",
    ["SPY", "QQQ", "VTI", "AAPL", "MSFT", "BND", "GLD"],
    default=["SPY", "QQQ"]
)

if symbols:
    st.markdown("**仓位分配**:")
    cols = st.columns(len(symbols))
    allocations = {}
    total = 0
    
    for i, symbol in enumerate(cols):
        with symbol:
            allocations[symbol] = st.number_input(
                f"{symbol} (%)",
                min_value=0,
                max_value=100,
                value=100//len(symbols)
            )
            total += allocations[symbol]
    
    if total != 100:
        st.error(f"❌ 仓位总和为{total}%，应为 100%")
    else:
        st.success("✅ 仓位配置正确")
        
        # 饼图预览
        fig = px.pie(values=list(allocations.values()), names=list(allocations.keys()))
        st.plotly_chart(fig)
```

**修改文件**:
- `services/dashboard/pages/0_新手引导.py` (第 3 步增强)

---

### 4. 调仓管理页面 UI 不友好 ❌

#### 4.1 回撤档位无说明

**问题**:
```
回撤档位：D15 🟡
```
用户看不懂 D15 是什么意思，有什么作用。

**修复方案**:
```python
st.markdown("#### 回撤档位 ❓")
with st.expander("❓ 什么是回撤档位", expanded=False):
    st.markdown("""
**回撤档位**根据 SPY 从峰值下跌的幅度判断：

| 档位 | 回撤幅度 | 操作 |
|------|----------|------|
| D15 🟡 | ≥15% | 动用 10% SGOV |
| D25 🟠 | ≥25% | 动用 25% SGOV |
| D35 🔴 | ≥35% | 动用 40% SGOV |
| D45 🔴 | ≥45% | 动用 25% SGOV |

每档只触发一次，创新高后重置。
""")
```

#### 4.2 保险丝状态无说明

**问题**:
```
保险丝状态：NORMAL 🟢
```
用户不知道保险丝是干什么的。

**修复方案**:
```python
st.markdown("#### 保险丝状态 ❓")
with st.expander("❓ 什么是软保险丝", expanded=False):
    st.markdown("""
**软保险丝**在组合大幅回撤时保护本金：

- 触发条件：组合回撤 ≥ 50%
- 操作：每周渐进减仓
  - QQQ -5%
  - SGOV +5%
- 直到回撤 < 45% 停止

目的：避免在极端行情下继续满仓。
""")
```

#### 4.3 再平衡偏离无设置入口

**问题**:
```
再平衡偏离：<8%
```
用户不知道这个 8% 在哪里设置。

**修复方案**:
```python
st.markdown("#### 再平衡偏离 ❓")
with st.expander("❓ 什么是再平衡偏离", expanded=False):
    st.markdown(f"""
**再平衡偏离**决定何时触发调仓：

- 当前阈值：±{threshold}%
- 含义：当实际仓位与目标仓位偏差超过此值时触发调仓
- 示例：目标 QQQ 60%，实际 68% → 偏离 8% → 触发调仓

**修改设置**：
前往侧边栏 → 修改配置 → 偏离阈值
""")
```

**修改文件**:
- `services/dashboard/pages/9_调仓管理.py`

---

## 📋 修复清单

### 紧急修复（P0）
- [ ] **新手引导最大回撤计算** - 改为动态计算
- [ ] **调仓管理 UI 说明** - 添加问号帮助

### 高优先（P1）
- [ ] **定投回测功能** - 新增回测页面
- [ ] **长线账户仓位设置** - 问卷第 3 步增强

### 中优先（P2）
- [ ] **调仓设置 UI** - 侧边栏配置优化
- [ ] **用户指南更新** - 补充详细说明

---

## 🎯 用户视角测试计划

### 场景 1：新手用户填写问卷

**用户**: 投资新手小李  
**流程**:
1. 打开新手引导
2. 填写 5 步问卷
3. 查看推荐配置
4. **验证**: 最大回撤是否合理（股票 85% 应显示<50% 左右）

**预期结果**:
- ✅ 最大回撤与股票仓位匹配
- ✅ 可配置定投标的和占比
- ✅ 实时预览配置饼图

---

### 场景 2：查看调仓管理

**用户**: 投资经理小王  
**流程**:
1. 打开调仓管理页面
2. 查看回撤档位
3. 点击问号查看说明
4. 查看保险丝状态说明
5. 查看再平衡偏离说明

**预期结果**:
- ✅ 所有专业术语都有问号帮助
- ✅ 点击后显示详细说明
- ✅ 0 基础用户也能看懂

---

### 场景 3：策略回测

**用户**: 量化爱好者小张  
**流程**:
1. 完成问卷
2. 点击"查看回测"
3. 选择回测 5 年
4. 查看回测结果

**预期结果**:
- ✅ 展示年化收益、最大回撤、夏普比率
- ✅ 对比基准指数
- ✅ 可视化净值曲线

---

## ✅ 验收标准

### 新手引导
- ✅ 最大回撤动态计算（与股票仓位匹配）
- ✅ 可配置定投标的和占比
- ✅ 实时预览配置

### 调仓管理
- ✅ 所有专业术语有问号帮助
- ✅ 说明清晰易懂
- ✅ 0 基础用户可理解

### 策略回测
- ✅ 可自定义回测年限
- ✅ 展示完整回测指标
- ✅ 可视化图表

---

## 📄 文档更新计划

### 新增文档
1. `docs/QUESTIONNAIRE_GUIDE.md` - 问卷填写指南
2. `docs/BACKTEST_USER_GUIDE.md` - 回测功能使用指南
3. `docs/REBALANCE_UI_EXPLAINED.md` - 调仓管理 UI 详解

### 更新文档
1. `docs/GETTING_STARTED_GUIDE.md` - 补充问卷说明
2. `docs/NEW_FEATURES_v0.4.0.md` - 添加新功能说明

---

## ⏳ 下一步行动

### 立即执行
1. 修复新手引导最大回撤计算
2. 添加调仓管理 UI 问号帮助

### 本周完成
3. 实现定投回测功能
4. 增强问卷第 3 步仓位配置

### 下周完成
5. 完善用户文档
6. 全量用户视角测试

---

**当前状态**: ⏳ **问题已识别，待修复**

**预计完成时间**: 2026-03-14  
**测试状态**: ⏳ 待测试  
**验收状态**: ⏳ 待修复
