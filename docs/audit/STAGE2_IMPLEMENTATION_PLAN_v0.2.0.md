# 阶段 2 (P1) 实施计划

**版本**: v0.1.3 → v0.2.0  
**目标**: 自动执行 & TCA 分析  
**工时**: 13 人天  
**状态**: 📋 待执行

---

## 📋 任务清单

### **Task 2.1: 定投实际执行** (2d)

**目标**: 实现定投引擎实际下单功能

**文件**:
- `libs/rebalancer/auto_invest_engine.py` (新文件)
- `libs/scheduler/task_executor.py` (更新)

**内容**:
```python
class AutoInvestEngine:
    def execute_plan(self, plan: InvestPlan) -> ExecutionResult
    def place_order(self, symbol, amount_usd) -> OrderResult
    def record_execution(self, execution: InvestExecution)
```

**验收**:
- [ ] 定投实际下单
- [ ] 执行记录入库
- [ ] 错误处理完善
- [ ] 单元测试通过

---

### **Task 2.2: 调仓引擎实现** (3d)

**目标**: 实现完整的调仓引擎

**文件**:
- `libs/rebalancer/rebalance_engine.py` (新文件)
- `libs/scheduler/task_executor.py` (更新)

**内容**:
```python
class RebalanceEngine:
    def calculate_target_weights(portfolio) -> dict
    def calculate_deviation(current, target) -> dict
    def generate_rebalance_trades(deviation) -> list[Trade]
    def execute_rebalance(trades) -> ExecutionResult
```

**验收**:
- [ ] 偏差计算正确
- [ ] 调仓订单生成
- [ ] 周频/日频执行
- [ ] 执行记录完整

---

### **Task 2.3: TCA 分析** (2d)

**目标**: 交易成本分析

**文件**:
- `libs/tca/analyzer.py` (新文件)
- `libs/schemas/tca.py` (新文件)
- `libs/db/repo.py` (更新)

**内容**:
```python
class TCAAnalyzer:
    def calculate_slippage(order, fill) -> float
    def calculate_market_impact(order, volume) -> float
    def calculate_timing_cost(order, benchmark) -> float
    def generate_tca_report(order_id) -> TCAMetrics
```

**验收**:
- [ ] 滑点计算正确
- [ ] 市场冲击计算
- [ ] 时机成本计算
- [ ] TCA 报告生成

---

### **Task 2.4: 纪律评分系统** (2d)

**目标**: 实现交易纪律评分

**文件**:
- `libs/discipline/scorer.py` (新文件)
- `libs/schemas/discipline.py` (新文件)

**内容**:
```python
class DisciplineScorer:
    def calculate_plan_adherence_score(trade, plan) -> float
    def calculate_execution_quality_score(trade) -> float
    def calculate_risk_respect_score(trade, policy) -> float
    def calculate_overall_score(trade) -> DisciplineScore
```

**验收**:
- [ ] 计划依从性评分
- [ ] 执行质量评分
- [ ] 风险尊重评分
- [ ] 综合评分计算

---

### **Task 2.5: scheduler 真实进程** (1d)

**目标**: 实现真实的 scheduler 服务进程

**文件**:
- `services/scheduler/main.py` (新文件)
- `services/scheduler/Dockerfile` (新文件)
- `docker-compose.yml` (更新)

**内容**:
```python
from libs.scheduler.task_executor import init_scheduler

def main():
    executor = init_scheduler()
    
    # 注册定时任务
    executor.add_cron_job(
        func=run_daily_analysis,
        cron_expression="0 9 * * 1-5",
        job_id="daily_analysis",
    )
    
    executor.add_cron_job(
        func=run_post_trade_scan,
        cron_expression="0 */6 * * *",
        job_id="post_trade_scan",
    )
    
    # 保持运行
    while True:
        time.sleep(60)
```

**验收**:
- [ ] Docker 容器运行
- [ ] 定时任务注册
- [ ] 健康检查端点
- [ ] 日志记录完整

---

### **Task 2.6: 限额持久化** (1d)

**目标**: 实现自动交易限额持久化

**文件**:
- `libs/execution/auto_control.py` (更新)
- `libs/db/repo.py` (更新)

**内容**:
```python
class AutoTradingController:
    def __init__(self, use_db=True):
        self._daily_count = self._load_from_db()
        self._daily_amount = self._load_from_db()
    
    def _persist_to_db(self):
        # 保存到 Redis 或 PostgreSQL
    
    def check_limit(self, amount) -> bool:
        # 检查限额
    
    def record_trade(self, amount):
        # 记录交易并更新限额
```

**验收**:
- [ ] 限额持久化
- [ ] 重启不丢失
- [ ] Redis/DB 存储
- [ ] 限额检查生效

---

### **Task 2.7: 单元测试 80%** (2d)

**目标**: 核心功能单元测试覆盖率 80%+

**文件**:
- `tests/unit/test_auto_invest.py`
- `tests/unit/test_rebalance.py`
- `tests/unit/test_tca.py`
- `tests/unit/test_discipline.py`
- `tests/unit/test_scheduler.py`

**验收**:
- [ ] 覆盖率 ≥80%
- [ ] 所有测试通过
- [ ] CI/CD 集成
- [ ] 测试报告生成

---

### **Task 2.8: 集成测试** (2d)

**目标**: 完整工作流集成测试

**文件**:
- `tests/integration/test_auto_invest_workflow.py`
- `tests/integration/test_rebalance_workflow.py`
- `tests/integration/test_tca_workflow.py`

**验收**:
- [ ] 定投工作流测试
- [ ] 调仓工作流测试
- [ ] TCA 工作流测试
- [ ] 所有测试通过

---

## 📊 验收标准

### **代码质量**
- [ ] 单元测试覆盖率 ≥80%
- [ ] 集成测试 100% 通过
- [ ] Lint 错误 0
- [ ] Type 错误 0

### **功能完整性**
- [ ] 定投实际执行 100%
- [ ] 调仓引擎完整
- [ ] TCA 分析完整
- [ ] 纪律评分完整
- [ ] scheduler 真实运行
- [ ] 限额持久化生效

### **性能指标**
- [ ] 定投执行 <1s
- [ ] 调仓计算 <2s
- [ ] TCA 报告 <500ms
- [ ] 纪律评分 <100ms
- [ ] 定时任务准点率 100%

### **文档完整性**
- [ ] 阶段 2 实施报告
- [ ] API 文档
- [ ] 用户指南更新
- [ ] 测试报告

---

## 🎯 里程碑

| 里程碑 | 目标日期 | 状态 |
|--------|----------|------|
| Task 2.1-2.3 完成 | Day 7 | 📋 待执行 |
| Task 2.4-2.6 完成 | Day 10 | 📋 待执行 |
| Task 2.7-2.8 完成 | Day 13 | 📋 待执行 |
| v0.2.0 tag | Day 13 结束 | 📋 待执行 |

---

## 📋 交付物

1. **代码**
   - 定投执行引擎
   - 调仓引擎
   - TCA 分析
   - 纪律评分
   - scheduler 服务
   - 限额持久化

2. **文档**
   - 阶段 2 实施报告
   - API 文档
   - 测试报告（覆盖率 80%+）
   - 用户指南更新

3. **Git Tag**
   - v0.2.0 - 阶段 2 完成
   - v0.2.0-final - 生产就绪

---

## ⚠️ 风险控制

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 定投执行复杂 | 延期 | 分批实现，先简单后复杂 |
| 调仓算法复杂 | 质量风险 | 参考业界最佳实践 |
| TCA 数据需求 | 数据缺失 | 降级处理，优先核心指标 |
| 测试覆盖率不达标 | 质量风险 | 优先核心功能测试 |

---

**准备开始阶段 2！** 🚀
