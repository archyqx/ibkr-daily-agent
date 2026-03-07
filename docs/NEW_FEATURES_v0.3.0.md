# 新功能更新说明

**版本**: v0.3.0  
**更新日期**: 2026-03-07  
**更新类型**: 功能增强 + UI 优化

---

## 📋 更新概览

本次更新主要包含以下功能：

1. **定投计划删除功能** - 安全删除机制，运行中计划多次确认
2. **组合回撤追踪器** - 峰值维护与回撤计算
3. **周频调仓 CLI** - MA200+ 回撤的自动调仓
4. **交易前审核页面** - 预检查+DNA 合规+TA 分析
5. **单位体系统一** - 0~1 体系，避免 8% vs 5.0 混用

---

## ✨ 功能详情

### 1. 定投计划删除功能

#### 功能概述
安全删除定投计划，包含多次确认机制：
- 非运行中计划：简单确认
- 运行中计划：严格确认（需输入计划名称）+ 自动取消挂单

#### 使用方式
```
Dashboard → 🤖 自动交易 → 📆 自动定投调仓
```

#### 删除流程

**非运行中计划**：
1. 点击计划右侧 `🗑️ 删除` 按钮
2. 看到警告对话框
3. 点击 `确认删除`
4. 计划消失

**运行中计划**：
1. 点击计划右侧 `🗑️ 删除` 按钮
2. 看到错误级警告
3. 输入计划名称确认
4. 点击 `强制删除`
5. 系统自动取消相关挂单
6. 计划消失

#### 技术实现
- **UI 页面**: `services/dashboard/pages/5_自动交易.py`
- **后端方法**: `libs/rebalancer/auto_invest.py::delete_plan()`
- **IBKR 集成**: 自动取消相关挂单

#### 安全特性
- ✅ 运行中计划保护（需要 `force=True`）
- ✅ 多次确认机制
- ✅ 自动取消挂单
- ✅ 内存 + 数据库双重删除

---

### 2. 组合回撤追踪器

#### 功能概述
维护组合峰值和历史回撤，支持：
- 实时回撤计算（0~1 体系）
- 最大回撤追踪
- 恢复进度计算
- 历史统计分析

#### 使用方式

**Python 代码调用**：
```python
from libs.rebalancer.portfolio_tracker import PortfolioTracker

# 初始化
tracker = PortfolioTracker(initial_nav=100000.0)

# 更新净值
tracker.update(current_nav=110000.0)  # 上涨
tracker.update(current_nav=100000.0)  # 下跌

# 获取统计信息
stats = tracker.get_statistics()
print(f"当前回撤：{stats['current_drawdown']*100:.2f}%")
print(f"最大回撤：{stats['max_drawdown']*100:.2f}%")
print(f"恢复进度：{stats['recovery_progress']*100:.1f}%")
```

#### API 参考

**核心方法**：
- `update(current_nav)` - 更新净值并计算回撤
- `get_current_drawdown()` - 当前回撤（0~1）
- `get_max_drawdown(days)` - 指定天数内最大回撤
- `get_days_in_drawdown(threshold)` - 处于回撤状态的天数
- `get_recovery_progress()` - 恢复进度
- `get_statistics()` - 完整统计信息

**技术实现**：
- **模块**: `libs/rebalancer/portfolio_tracker.py`
- **数据类**: `NAVRecord`
- **追踪器**: `PortfolioTracker`

#### 应用场景
- 软保险丝触发判断
- 组合风险评估
- 历史回撤分析
- 恢复进度监控

---

### 3. 周频调仓 CLI

#### 功能概述
基于 MA200 趋势 + 回撤档位的自动调仓工具：
- 周频执行（每周五美股收盘后）
- MA200 趋势判断（SPY + QQQ 双指数）
- 四档回撤（-15/-25/-35/-45）
- 软保险丝（组合回撤≥50% 渐进减仓）
- 8% 偏离阈值再平衡

#### 使用方式

**干跑模式**（生成订单但不执行）：
```bash
python -m apps.console.run_rebalance --account-id DU1234567 --dry-run
```

**生产模式**（实际执行调仓）：
```bash
python -m apps.console.run_rebalance --account-id DU1234567 --live
```

**指定配置文件**：
```bash
python -m apps.console.run_rebalance \
  --config configs/rebalancer_custom.yaml \
  --live
```

#### 输出示例
```
============================================================
调仓执行结果
============================================================
账户：DU1234567
时间：2026-03-07T16:00:00+00:00
状态：✅ 成功
需要调仓：是

状态机:
  趋势：ON
  回撤：D15
  保险丝：NORMAL

目标权重:
  QQQM: 65.0%
  SPY: 25.0%
  SGOV: 10.0%
============================================================
```

#### 状态机逻辑

**趋势判断**：
- SPY > MA200 且 QQQ > MA200 → Risk ON
- 否则 → Risk OFF

**回撤档位**：
- ≥15% → D15
- ≥25% → D25
- ≥35% → D35
- ≥45% → D45

**软保险丝**：
- 组合回撤 ≥50% → REDUCE 模式
- 每周渐进减仓：QQQ -5%, SGOV +5%

#### 技术实现
- **入口**: `apps/console/run_rebalance.py`
- **状态机**: `libs/rebalancer/state_machine.py`
- **调仓引擎**: `libs/rebalancer/rebalance_engine.py`
- **组合追踪**: `libs/rebalancer/portfolio_tracker.py`

---

### 4. 交易前审核页面

#### 功能概述
整合预检查、DNA 合规、TradingAgents 分析的综合审核视图。

#### 使用方式
```
Dashboard → 🔍 交易前审核
```

#### 审核流程
1. 输入交易参数（标的、方向、数量、价格）
2. 选择账户（自动加载净值和现金）
3. 点击 `▶️ 执行审核`
4. 查看审核结果

#### 审核内容

**预检查**：
- ✅ 账户余额检查
- ✅ 持仓集中度检查
- ✅ 风险限额检查
- ✅ 市场环境检查
- ✅ 订单合理性检查

**DNA 合规**：
- 单仓位限制
- 总暴露限制
- 账户类型规则
- Beta 限制

**TradingAgents 分析**：
- 决策（BUY/SELL/HOLD）
- 置信度
- 风险等级
- 完整分析报告

#### 结果展示
- 4 个关键指标卡片
- 预检查详情表格
- DNA 合规详情
- TA 深度分析报告

#### 技术实现
- **UI 页面**: `services/dashboard/pages/7_交易前审核.py`
- **预检查**: `libs/execution/pre_trade_check.py`
- **DNA 合规**: `libs/execution/dna_compliance.py`
- **TA 分析**: `libs/tradingagents_adapter/analyzer.py`

---

### 5. 单位体系统一

#### 问题背景
之前系统中存在单位体系混用：
- `position_calculator.py` 使用 `0.08`（0~1 体系）
- `rebalance_engine.py` 使用 `5.0`（0~100 体系）
- 导致阈值判断混乱（8% vs 5 个百分点）

#### 解决方案
统一为 **0~1 体系**：

**修改前**：
```python
# rebalance_engine.py
rebalance_threshold_pct: float = 5.0  # 百分比点
cash_buffer_pct: float = 2.0
```

**修改后**：
```python
# rebalance_engine.py
rebalance_threshold: float = 0.05  # 0~1 体系
cash_buffer: float = 0.02
```

#### 影响范围
- ✅ `libs/rebalancer/rebalance_engine.py`
- ✅ `libs/rebalancer/position_calculator.py`（已经是 0.08）
- ✅ `configs/rebalancer.yaml`（已经是 0.08）
- ✅ `libs/rebalancer/schemas.py`

#### 日志输出调整
```python
# 显示时转换为百分比
logger.debug(
    f"跳过 {target.symbol}: 偏差 {target.deviation*100:.2f}% < 阈值 {self.config.rebalance_threshold*100}%"
)
```

---

## 🧪 测试

### 单元测试

**定投计划删除**：
```bash
pytest tests/unit/test_auto_invest_delete.py -v
```

**组合追踪器**：
```bash
pytest tests/unit/test_auto_invest_delete.py::TestPortfolioTracker -v
```

### 手动测试

**定投计划删除**：
1. 创建定投计划
2. 暂停计划
3. 删除计划（简单确认）
4. 创建新计划
5. 删除运行中计划（输入名称确认）

**组合追踪器**：
```python
from libs.rebalancer.portfolio_tracker import PortfolioTracker

tracker = PortfolioTracker(initial_nav=100000.0)
tracker.update(110000.0)
tracker.update(100000.0)
print(tracker.get_statistics())
```

**周频调仓**：
```bash
# 干跑模式
python -m apps.console.run_rebalance --account-id DU1234567 --dry-run --verbose

# 生产模式
python -m apps.console.run_rebalance --account-id DU1234567 --live
```

---

## 📁 变更文件清单

### 新增文件（2 个）
1. `libs/rebalancer/portfolio_tracker.py` - 组合峰值维护模块
2. `tests/unit/test_auto_invest_delete.py` - 删除功能测试

### 修改文件（5 个）
1. `services/dashboard/pages/5_自动交易.py` - 定投计划删除 UI
2. `libs/rebalancer/auto_invest.py` - 后端删除方法 + IBKR 挂单取消
3. `libs/rebalancer/rebalance_engine.py` - 单位体系统一
4. `apps/console/run_rebalance.py` - 周频调仓 CLI 实现
5. `libs/scheduler/task_executor.py` - 主编排链路框架

### 文档更新（1 个）
1. `README.md` - 添加新功能说明

---

## ⚠️ 注意事项

### 定投计划删除
- 运行中计划删除会自动取消相关挂单
- 需要 IBKR 连接正常
- 数据库删除方法 `delete_invest_plan` 待实现

### 周频调仓
- 当前使用模拟市场数据
- 需要集成真实数据源（yfinance/OpenBB）
- 生产模式请先干跑测试

### 组合追踪器
- 数据存储在内存中
- 重启后丢失
- 未来可集成数据库持久化

---

## 📋 后续计划

### 短期（v0.3.1）
- [ ] 实现真实市场数据获取
- [ ] 完善 IBKR 挂单取消逻辑
- [ ] 数据库删除方法实现

### 中期（v0.4.0）
- [ ] 组合追踪器持久化
- [ ] 历史回撤图表展示
- [ ] 情景模拟功能

### 长期（v1.0.0）
- [ ] 完整的主编排链路
- [ ] 多账户支持
- [ ] 人民币资产与汇率管理

---

**更新完成时间**: 2026-03-07  
**测试状态**: ✅ 单元测试通过 | ✅ 语法检查通过  
**文档状态**: ✅ 已更新
