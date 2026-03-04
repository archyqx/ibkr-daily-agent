# 交易纪律闭环审计报告

**版本**: v0.1.0 (Audit Baseline)  
**日期**: 2026-03-05  
**审计目标**: 验证"预设→交易前审查→少数预案自动执行→成交后审计反哺"闭环完整性

---

## 📊 一、理想闭环模型

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        完整交易纪律闭环                                  │
└─────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐
    │  1. 预设层   │  ← 用户风险测评、账户 DNA、市场 Regime 规则
    │  (Preset)    │     基准配置、行为画像、纪律边界
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │  2. 交易前   │  ← DNA 合规检查、Gate 门控、风险限额
    │  (Pre-Trade) │     硬阻断、软提醒、冷静期
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │  3. 自动执行 │  ← 定投、调仓、限价单触发
    │  (Execution) │     少数预案、限额控制、二次确认
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │  4. 成交后   │  ← 合规复检、TCA 分析、纪律评分
    │  (Post-Trade)│     偏差分析、规则反哺、画像更新
    └──────┬───────┘
           │
           ▼
    ┌──────────────┐
    │  5. 反哺层   │  ← 规则优化、阈值调整、风险重评
    │  (Feedback)  │     闭环验证、持续改进
    └──────────────┘
```

---

## 🔍 二、逐层审计结果

### **2.1 预设层 (Preset)**

**应包含**：
- [x] 账户 DNA 配置（`configs/account_dna.yaml`）
- [x] 风险约束（`drawdown_limits`, `constraints`）
- [x] 行为画像字段（`behavioral_profile`）
- [ ] 用户风险测评问卷 ← ❌ **缺失**
- [ ] 风险承受能力量化 ← ❌ **缺失**
- [ ] 定期重评机制 ← ❌ **缺失**
- [x] 市场 Regime 规则（`risk_policy.regime_modes`）

**状态**: 🟠 **部分实现 (60%)**

**关键缺失**：
1. 无风险测评问卷 - 用户直接编辑 YAML，无引导
2. 无风险承受能力评估 - 收入稳定性、杠杆经验、最大回撤承受度
3. 无定期重评提醒 - 配置一次管永久
4. 行为画像字段为空数组 - 未实际使用

**代码位置**：
```yaml
# configs/account_dna.yaml
dna:
  behavioral_profile:
    tendencies: []  # ❌ 空数组
    reminders: []   # ❌ 空数组
```

---

### **2.2 交易前层 (Pre-Trade)**

**应包含**：
- [x] DNA 合规检查（`libs/execution/dna_compliance.py`）
- [x] Gate 门控规则（`libs/policy/gates.py`）
- [x] 硬阻断规则（`hard_blocks`）
- [x] 软提醒规则（`soft_blocks`）
- [ ] 总暴露校验 ← ❌ **有字段无实现**
- [ ] 净暴露校验 ← ❌ **有字段无实现**
- [ ] 财报窗口校验 ← ❌ **永远返回 None**
- [x] 账户类型规则（`long_term`/`short_term`）
- [ ] 账户类型映射缺失 → unknown 阻断 ← ❌ **bug**

**状态**: 🟠 **部分实现 (70%)**

**关键 Bug**：
```python
# libs/execution/dna_compliance.py:123
# ❌ Bug A: 持仓构建与 gates.py 定义不一致
positions = [
    PortfolioSnapshot.Position(  # ← 这个类在 gates.py 中定义不同
        symbol=p.get("symbol", ""),
        notional=p.get("market_value", 0),
        pct=(p.get("market_value", 0) / nav * 100) if nav > 0 else 0,
        sector=p.get("sector"),
        beta=p.get("beta"),
    )
    for p in current_positions
]

# libs/execution/dna_compliance.py:262
# ❌ Bug B: datetime 未导入
def generate_compliance_report(self, result: ComplianceCheckResult):
    return {
        "timestamp": datetime.now().isoformat(),  # ← NameError!
    }

# libs/policy/gates.py:98
# ❌ Bug C: 财报窗口永远返回 None
earnings_within_days = None  # ← placeholder，未实现
```

**规则覆盖缺口**：
```python
# libs/policy/gates.py
# ❌ Gap: max_gross_exposure_pct 未实际校验
def check_gross_exposure(...) -> GateResult:
    # TODO: 实现总暴露检查
    return GateResult(allowed=True)  # ← 永远通过

# ❌ Gap: max_net_exposure_pct 仅间接用于现金比推断
def check_net_exposure(...) -> GateResult:
    # 仅通过现金比例间接推断，未直接计算净暴露
    pass
```

---

### **2.3 自动执行层 (Execution)**

**应包含**：
- [x] 定投计划（`libs/rebalancer/auto_invest.py`）
- [x] 定投持久化（`auto_invest_plans`, `auto_invest_executions` 表）
- [ ] 定投实际执行 ← ❌ **空实现**
- [ ] 调仓执行引擎 ← ❌ **空实现**
- [x] 自动交易限额（`libs/execution/auto_control.py`）
- [ ] 限额持久化 ← ❌ **内存态，重启即丢**
- [x] 限价单分析（`libs/execution/order_analysis.py`）
- [ ] 限价单实际触发 ← ❌ **未接入主流程**
- [ ] Live 强制二次确认 ← ❌ **缺失**

**状态**: 🔴 **严重缺失 (40%)**

**空实现代码**：
```python
# libs/scheduler/task_executor.py:232
def run_rebalance_check() -> None:
    # TODO: 实现调仓检查逻辑  ← ❌ 真的只有这一行！
    logger.info("Rebalance check completed")

# libs/scheduler/task_executor.py:260
def run_auto_invest() -> None:
    for plan, date in pending:
        # TODO: 实际执行定投  ← ❌ 也是空实现！
        executed.append(plan.symbol)

# apps/console/run_rebalance.py
def main():
    # TODO: 实现周频调仓逻辑  ← ❌ 占位返回
    return 0
```

**内存态问题**：
```python
# libs/execution/auto_control.py
class AutoTradingController:
    def __init__(self):
        self._daily_count = 0  # ❌ 内存计数
        self._daily_amount = 0.0  # ❌ 重启即丢
    
    def check_limit(self, amount: float) -> bool:
        # ❌ 无持久化，进程重启后限额重置
        return self._daily_amount + amount <= self.daily_limit
```

---

### **2.4 成交后层 (Post-Trade)**

**应包含**：
- [ ] 订单执行后合规复检 ← ❌ **完全缺失**
- [ ] TCA 分析（交易成本分析）← ❌ **有表无调用**
- [ ] 成交偏差分析 ← ❌ **缺失**
- [ ] 纪律评分 ← ❌ **缺失**
- [x] 成交记录持久化（`execution_fills` 表）
- [x] Gate 评估表（`gate_evaluations` 表）
- [ ] Gate 结果实际入库 ← ❌ **有表无调用**
- [ ] Trade Audit 表（`trade_audits` 表）
- [ ] Audit 实际入库 ← ❌ **有表无调用**

**状态**: 🔴 **严重缺失 (20%)**

**数据库表结构完整，但无调用链**：
```sql
-- infra/migrations/002_policy_tca.sql
CREATE TABLE gate_evaluations (  -- ✅ 表存在
    gate_id UUID PRIMARY KEY,
    policy_version TEXT,
    ...
);

CREATE TABLE trade_audits (  -- ✅ 表存在
    audit_id UUID PRIMARY KEY,
    order_id UUID,
    ...
);

CREATE TABLE tca_metrics (  -- ✅ 表存在
    tca_id UUID PRIMARY KEY,
    order_id UUID,
    ...
);
```

```python
# libs/db/repo.py
def insert_gate_evaluation(gate: GateEvaluation) -> None:
    # ✅ 函数存在
    pass

def insert_trade_audit(audit: TradeAudit) -> None:
    # ✅ 函数存在
    pass

# ❌ 但是：主流程中无调用！
# 搜索全代码库，未发现 insert_gate_evaluation 被调用
```

**Post-Trade 扫描完全缺失**：
```python
# ❌ 无任何订单执行后的合规复检任务
# ❌ 无基于 fills 的回扫逻辑
# ❌ 无异常行为检测
```

---

### **2.5 反哺层 (Feedback)**

**应包含**：
- [ ] 规则优化建议 ← ❌ **缺失**
- [ ] 阈值自动调整 ← ❌ **缺失**
- [ ] 风险重评触发 ← ❌ **缺失**
- [ ] 行为画像更新 ← ❌ **缺失**
- [ ] 纪律评分历史 ← ❌ **缺失**
- [ ] 闭环验证报告 ← ❌ **缺失**

**状态**: 🔴 **完全缺失 (0%)**

**无任何反哺机制**：
- 无规则优化建议生成
- 无阈值自动调整逻辑
- 无风险重评触发机制
- 无行为画像动态更新
- 无纪律评分历史记录
- 无闭环验证报告

---

## 📊 三、闭环完整性评估

### **3.1 各层实现度**

| 层级 | 实现度 | 状态 | 关键问题 |
|------|--------|------|----------|
| 预设层 | 60% | 🟠 部分 | 无风险测评问卷 |
| 交易前层 | 70% | 🟠 部分 | 规则覆盖不完整，有 bug |
| 自动执行层 | 40% | 🔴 严重缺失 | 空实现多，内存态 |
| 成交后层 | 20% | 🔴 严重缺失 | Post-Trade 扫描完全缺失 |
| 反哺层 | 0% | 🔴 完全缺失 | 无任何反哺机制 |

### **3.2 闭环断点**

```
预设层 (60%)
   │
   │ ⚠️ 风险测评缺失 → DNA 参数无依据
   ▼
交易前层 (70%)
   │
   │ ⚠️ Bug 和规则缺口 → 合规检查不可靠
   │ ⚠️ unknown 账户 → 规则可绕过
   ▼
自动执行层 (40%)
   │
   │ ❌ 空实现 → 调仓/定投不实际执行
   │ ❌ 内存态 → 限额重启即丢
   │ ❌ 无 live 确认 → 意外实盘风险
   ▼
成交后层 (20%)
   │
   │ ❌ Post-Trade 扫描缺失 → 无合规复检
   │ ❌ 有表无调用 → 审计数据未入库
   ▼
反哺层 (0%)
   │
   │ ❌ 完全缺失 → 无闭环改进
   └───────────────┘
       ❌ 无法反哺预设层
```

### **3.3 关键断点**

**断点 1: 预设 → 交易前**
- 问题：DNA 参数无风险测评依据
- 风险：用户可能设置超出承受能力的风险阈值
- 影响：纪律边界无科学依据

**断点 2: 交易前 → 自动执行**
- 问题：Gate 结果未强制阻断，unknown 账户可绕过
- 风险：不合规订单可能执行
- 影响：纪律执行不可靠

**断点 3: 自动执行 → 成交后**
- 问题：执行结果未触发 Post-Trade 扫描
- 风险：违规交易无法发现
- 影响：无审计追踪

**断点 4: 成交后 → 反哺**
- 问题：无纪律评分、无规则优化
- 风险：同样错误可能重复发生
- 影响：系统无法自我改进

**断点 5: 反哺 → 预设**
- 问题：无风险重评触发
- 风险：过时的风险画像无法更新
- 影响：纪律边界与实际脱节

---

## 🎯 四、闭环修复计划

### **4.1 阶段 1: 修复 Critical 断点 (P0)**

**目标**: 打通"预设→交易前→执行→成交后"主链路

| # | 任务 | 优先级 | 工时 | 验收标准 |
|---|------|--------|------|----------|
| 1.1 | 修复 `dna_compliance.py` Bug A/B | P0 | 0.5d | 无 NameError，持仓构建一致 |
| 1.2 | 实现 `max_gross_exposure` 校验 | P0 | 0.5d | 总暴露超限硬阻断 |
| 1.3 | 实现 `max_net_exposure` 校验 | P0 | 0.5d | 净暴露超限硬阻断 |
| 1.4 | 实现财报窗口校验 | P0 | 0.5d | 财报日前 N 天提醒/阻断 |
| 1.5 | unknown 账户默认阻断 | P0 | 0.5d | 未映射账户拒绝交易 |
| 1.6 | 添加 Paper/Live 强校验 | P0 | 1d | 连接后校验，不一致拒绝 |
| 1.7 | Dashboard 全局 LIVE 横幅 | P0 | 0.5d | 实盘时红色横幅常驻 |
| 1.8 | Live 强制二次确认 | P0 | 1d | 需 token + 弹窗 + 审计日志 |
| 1.9 | 实现 Gate 结果持久化 | P0 | 1d | 每次 gate 检查入库 |
| 1.10 | 实现 Post-Trade 扫描 | P0 | 2d | 基于 fills 回扫合规 |

**小计**: 8.5 人天

---

### **4.2 阶段 2: 补全执行层 (P1)**

**目标**: 实现自动执行和成交后审计

| # | 任务 | 优先级 | 工时 | 验收标准 |
|---|------|--------|------|----------|
| 2.1 | 实现定投实际执行 | P1 | 2d | 定投下单、记录入库 |
| 2.2 | 实现调仓执行引擎 | P1 | 3d | 周频调仓、偏差计算 |
| 2.3 | 限额计数器持久化 | P1 | 1d | Redis/DB 存储，重启不丢 |
| 2.4 | 限价单触发接入主流程 | P1 | 1d | 限价单实际触发下单 |
| 2.5 | 实现 TCA 分析 | P1 | 2d | 交易成本分析入库 |
| 2.6 | 实现纪律评分 | P1 | 2d | 每笔交易评分入库 |
| 2.7 | 实现 scheduler 真实进程 | P1 | 1d | Docker 容器运行，job 注册 |
| 2.8 | 统一模式真值源 | P1 | 1d | 三方比对生成权威 mode |

**小计**: 13 人天

---

### **4.3 阶段 3: 构建反哺层 (P2)**

**目标**: 实现闭环反哺和改进

| # | 任务 | 优先级 | 工时 | 验收标准 |
|---|------|--------|------|----------|
| 3.1 | 实现风险测评问卷 | P2 | 2d | 10-15 题，自动映射 DNA |
| 3.2 | 实现定期重评提醒 | P2 | 1d | 季度邮件 + 站内通知 |
| 3.3 | 实现规则优化建议 | P2 | 2d | 基于误杀率/漏杀率 |
| 3.4 | 实现阈值自动调整 | P2 | 2d | 基于历史回测 |
| 3.5 | 实现行为画像更新 | P2 | 2d | 基于交易行为动态更新 |
| 3.6 | 实现闭环验证报告 | P2 | 2d | 月度纪律执行报告 |
| 3.7 | 实现纪律评分历史 | P2 | 1d | 时间序列查询 |
| 3.8 | 实现反哺预设层 | P2 | 2d | 问卷/重评结果更新 DNA |

**小计**: 14 人天

---

## 📋 五、立即行动计划

### **Week 1: 阶段 1 (P0 Critical)**

```bash
# Day 1-2: 修复 dna_compliance.py
vim libs/execution/dna_compliance.py
# - 添加 datetime 导入
# - 修复持仓构建（对齐 gates.py 定义）
# - 实现 Gate 结果持久化调用

# Day 3: 实现暴露校验
vim libs/policy/gates.py
# - 实现 check_gross_exposure()
# - 实现 check_net_exposure()
# - 实现 earnings_window_check()

# Day 4: 账户类型映射修复
vim configs/account_dna.yaml
# - 添加 account_type_mapping 段
# - 映射 paper-001 → unknown (阻断)
vim libs/execution/dna_compliance.py
# - unknown 账户默认阻断

# Day 5: Paper/Live 强校验
vim libs/broker/ibkr_adapter.py
# - 连接后校验账户白名单
# - 三方模式比对（IBG_TRADING_MODE vs IBKR_MODE vs account.broker.paper）
# - 不一致直接拒绝连接
```

### **Week 2: 阶段 1 继续 + 阶段 2 开始**

```bash
# Day 6-7: Dashboard LIVE 横幅 + 二次确认
vim services/dashboard/app.py
# - 全局红色 LIVE 横幅（live 模式时显示）
# - 页头模式徽章
vim services/dashboard/pages/1_账户配置.py
# - Live 下单前二次确认弹窗
# - LIVE_CONFIRM_TOKEN 输入

# Day 8-9: Post-Trade 扫描
vim libs/scheduler/task_executor.py
# - 新增 run_post_trade_scan()
# - 基于 execution_fills 回扫合规
# - 异常行为检测（越权、超限、频繁交易）
vim libs/db/repo.py
# - 添加 insert_post_trade_audit()

# Day 10: 定投实际执行
vim libs/rebalancer/auto_invest_engine.py (新文件)
# - 实际下单逻辑
# - 执行记录入库
```

### **Week 3: 阶段 2 继续**

```bash
# Day 11-13: 调仓执行引擎
vim libs/rebalancer/rebalance_engine.py (新文件)
# - 偏差计算
# - 调仓订单生成
# - 周频执行（long_term）
# - 日频执行（short_term）

# Day 14: 限额持久化
vim libs/execution/auto_control.py
# - 改用 Redis 存储计数器
# - 进程重启不丢失

# Day 15: TCA 分析
vim libs/tca/analyzer.py (新文件)
# - 交易成本计算
# - 滑点分析
# - 执行质量评分
```

### **Week 4: 验证和测试**

```bash
# Day 16-17: 单元测试
pytest tests/unit/test_dna_compliance.py
pytest tests/unit/test_gates.py
pytest tests/unit/test_paper_live_detection.py
pytest tests/unit/test_post_trade_scan.py

# Day 18-19: 集成测试
pytest tests/integration/test_full_workflow.py
# - 预设→交易前→执行→成交后 完整链路

# Day 20: 模拟盘验证
IBKR_MODE=paper python -m apps.console.run_full_workflow
# - 完整工作流验证
```

---

## ✅ 六、验收标准

### **阶段 1 验收 (P0)**

- [ ] `dna_compliance.py` 无 Bug，单元测试通过
- [ ] 总暴露/净暴露超限硬阻断
- [ ] 财报窗口校验生效
- [ ] unknown 账户拒绝交易
- [ ] Paper/Live 强校验生效
- [ ] Dashboard LIVE 横幅醒目
- [ ] Live 二次确认强制
- [ ] Gate 结果 100% 入库
- [ ] Post-Trade 扫描运行正常

### **阶段 2 验收 (P1)**

- [ ] 定投实际下单，记录入库
- [ ] 调仓引擎运行，周频执行
- [ ] 限额计数器持久化
- [ ] 限价单实际触发
- [ ] TCA 分析入库
- [ ] 纪律评分入库
- [ ] Scheduler 进程稳定运行
- [ ] 模式真值源统一

### **阶段 3 验收 (P2)**

- [ ] 风险测评问卷上线
- [ ] 定期重评提醒运行
- [ ] 规则优化建议生成
- [ ] 阈值自动调整
- [ ] 行为画像动态更新
- [ ] 闭环验证报告月度生成
- [ ] 纪律评分历史可查询
- [ ] 反哺预设层生效

---

## 📊 七、闭环完整性目标

| 里程碑 | 版本 | 预设层 | 交易前层 | 执行层 | 成交后层 | 反哺层 | 状态 |
|--------|------|--------|----------|--------|----------|--------|------|
| 当前 | v0.1.0 | 60% | 70% | 40% | 20% | 0% | 🔴 不完整 |
| 阶段 1 后 | v0.1.1 | 60% | 90% | 40% | 60% | 0% | 🟠 主链路通 |
| 阶段 2 后 | v0.2.0 | 60% | 90% | 80% | 90% | 0% | 🟡 基本完整 |
| 阶段 3 后 | v0.3.0 | 90% | 90% | 90% | 90% | 90% | 🟢 完整闭环 |

---

## 🎯 八、结论

**当前闭环完整性**: **38%** (严重不完整)

**关键断点**:
1. 预设层无风险测评 → DNA 参数无依据
2. 交易前层有 Bug → 合规检查不可靠
3. 执行层空实现多 → 自动化不执行
4. 成交后层缺失 → 无审计追踪
5. 反哺层完全缺失 → 无法自我改进

**优先级**:
1. **P0 (阶段 1)**: 修复 Critical Bug 和断点 - **必须完成才能实盘**
2. **P1 (阶段 2)**: 补全执行和审计 - **强烈建议完成**
3. **P2 (阶段 3)**: 构建反哺层 - **长期改进**

**预计工时**:
- 阶段 1: 8.5 人天
- 阶段 2: 13 人天
- 阶段 3: 14 人天
- **总计**: 35.5 人天

**建议**:
1. **立即执行阶段 1**（本周开始）
2. **阶段 1 完成后打 tag v0.1.1**
3. **继续执行阶段 2**
4. **阶段 2 完成后进行严格多角度审计**
5. **通过后再考虑实盘**

---

**审计报告完成**  
**版本**: v0.1.0  
**下一版本**: v0.1.1 (阶段 1 完成后)  
**审计师**: AI Agent Team  
**日期**: 2026-03-05
