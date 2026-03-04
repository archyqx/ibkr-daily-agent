# Pre-Trade 完整流程实现状态

> 交易意图 → 证据包 → 规则校验 → 执行决策 → 下单 → 成交回流 → 审计

---

## 📊 功能实现总览

| 阶段 | 模块 | 状态 | 文件位置 |
|------|------|------|---------|
| **1. 交易意图** | TradeProposal 模型 | ✅ 已实现 | `libs/policy/gates.py` |
| | 意图收集 UI | ⚠️ 部分实现 | Dashboard 订单表单 |
| **2. 账户状态拉取** | Position/Cash/Exposure | ✅ 已实现 | `libs/broker/ibkr_adapter.py` |
| | PortfolioSnapshot | ✅ 已实现 | `libs/policy/gates.py` |
| **3. 证据包构建** | Evidence Pack Builder | ❌ 未实现 | 需新增 |
| | Tier0/1/2 分级 | ❌ 未实现 | 需新增 |
| **4. 规则校验** | Hard/Soft Gate | ✅ 已实现 | `libs/policy/gates.py` |
| | DNA 约束检查 | ✅ 已实现 | `libs/execution/dna_compliance.py` |
| **5. Pre-Trade IC** | ALLOW/BLOCK 决策 | ✅ 已实现 | `libs/policy/gates.py:GateResult` |
| | 执行计划生成 | ⚠️ 部分实现 | 需完善限价/分批逻辑 |
| **6. 用户确认** | 确认对话框 | ⚠️ 部分实现 | Dashboard 简单确认 |
| | Order Planner | ❌ 未实现 | 需新增 |
| **7. 下单执行** | 下单到 IBKR | ✅ 已实现 | `libs/broker/ibkr_adapter.py:place_order` |
| **8. 成交回流** | 成交监听 | ⚠️ 基础实现 | `fetch_recent_fills` |
| | Post-Trade Audit | ❌ 未实现 | 需新增 |
| **9. 行为统计** | 纪律分计算 | ❌ 未实现 | 需新增 |
| | Playbook 触发 | ❌ 未实现 | 需新增 |

---

## 🔍 详细分析

### ✅ 已完全实现

#### 1. TradeProposal（交易意图）
```python
# libs/policy/gates.py
class TradeProposal(BaseModel):
    symbol: str
    side: Literal["buy", "sell"]
    size_type: Literal["shares", "notional", "portfolio_pct"]
    size_value: float
    limit_price: Optional[float]
    thesis: str           # ✅ 交易理由
    invalidation: str     # ✅ 失效条件
    time_horizon_days: int # ✅ 时间范围
    tags: List[str]       # ✅ 标签（chase_high, falling_knife等）
```

#### 2. PortfolioSnapshot（账户状态）
```python
# libs/policy/gates.py
class PortfolioSnapshot(BaseModel):
    nav: float
    cash: float
    positions: List[Position]
    mode: Literal["normal", "defensive", "de_risk"]
```

#### 3. GateResult（Pre-Trade IC 输出）
```python
# libs/policy/gates.py
@dataclass
class GateResult:
    allowed: bool                    # ✅ ALLOW/BLOCK
    hard_blocks: List[str]          # ✅ 硬阻断原因
    soft_blocks: List[str]          # ✅ 软阻断原因
    requires_ack: List[str]         # ✅ 需确认项
    requires_event_plan: List[str]  # ✅ 需事件计划
    mode: Literal[...]              # ✅ 风险模式
    reason: str                     # ✅ 决策原因
```

#### 4. 基础规则检查
```python
# libs/policy/gates.py
checks = {
    "cash_ratio_below_min": ...,      # ✅ 现金比例
    "exceeds_max_single_position": ..., # ✅ 单票仓位上限
    "risk_mode_disallow_new_positions": ..., # ✅ 风险模式限制
    "chase_high_detector": ...,       # ✅ 追高检测
    "falling_knife_detector": ...,    # ✅ 接飞刀检测
    "earnings_within_days": ...,      # ⚠️ 占位符
}
```

---

### ❌ 未实现 / 需完善

#### 1. Evidence Pack Builder（证据包构建器）

**现状**：无统一证据包概念

**需要实现**：
```python
# 建议新增: libs/evidence/pack_builder.py

class EvidenceTier(Enum):
    TIER_0 = "tier_0"  # 客观事实（价格、持仓、财务数据）
    TIER_1 = "tier_1"  # 计算指标（估值、技术指标）
    TIER_2 = "tier_2"  # 主观判断（AI分析、新闻情绪）

class EvidenceItem:
    tier: EvidenceTier
    source: str          # 数据来源
    timestamp: datetime
    value: Any
    confidence: float    # 置信度（TIER_2需要）
    
class EvidencePack:
    symbol: str
    items: List[EvidenceItem]
    
    def get_tier0_facts(self) -> List[EvidenceItem]: ...
    def get_tier1_metrics(self) -> List[EvidenceItem]: ...
    def get_tier2_opinions(self) -> List[EvidenceItem]: ...
```

**工作内容**：
- [ ] 从 OpenBB 获取 Tier0/1 数据（价格、PE、RSI等）
- [ ] 从 TradingAgents 获取 Tier2 观点
- [ ] 统一打包为 EvidencePack

---

#### 2. Order Planner（执行计划生成）

**现状**：直接下单，无执行策略

**需要实现**：
```python
# 建议新增: libs/execution/order_planner.py

class ExecutionStrategy(Enum):
    MARKET = "market"           # 市价单
    LIMIT = "limit"             # 限价单
    TWAP = "twap"               # 时间加权平均价
    VWAP = "vwap"               # 成交量加权平均价
    ICEBERG = "iceberg"         # 冰山单（隐藏大单）
    TRAILING_STOP = "trailing"  # 移动止损

class ExecutionPlan:
    strategy: ExecutionStrategy
    total_size: float
    slices: List[OrderSlice]    # 分拆订单
    price_levels: List[float]   # 价格阶梯
    time_schedule: List[datetime]  # 时间计划
    stop_loss: Optional[float]  # 止损位
    take_profit: Optional[float]  # 止盈位
    validity_period: timedelta  # 有效期

class OrderPlanner:
    def create_plan(
        self,
        proposal: TradeProposal,
        market_conditions: MarketCondition,
        risk_tolerance: RiskProfile,
    ) -> ExecutionPlan:
        # 根据市场流动性和风险偏好生成执行计划
        ...
```

**工作内容**：
- [ ] 分析市场流动性（买卖盘深度）
- [ ] 大单分拆算法（避免冲击成本）
- [ ] 价格阶梯设置（网格交易）
- [ ] 止损/止盈位计算

---

#### 3. Post-Trade Audit（交易后审计）

**现状**：无审计记录

**需要实现**：
```python
# 建议新增: libs/audit/post_trade.py

class TradeExecution:
    order_id: UUID
    fills: List[Fill]           # 成交明细
    avg_price: float
    slippage_bps: float         # 滑点（基点）
    market_impact_bps: float    # 市场冲击
    execution_time_ms: int      # 执行耗时

class PostTradeAudit:
    trade: TradeExecution
    pre_trade_analysis: AnalysisResult
    gate_result: GateResult
    
    # 纪律评分
    discipline_score: float     # 0-100
    tags: List[str]             # 打标签
    
    def calculate_discipline_score(self) -> float:
        # 基于以下因素评分：
        # - 是否按计划执行
        # - 滑点是否在预期内
        # - 是否遵守了thesis/invalidation
        # - 情绪控制（有无追涨杀跌）
        ...
    
    def generate_lessons_learned(self) -> str:
        # 生成经验教训总结
        ...
```

**工作内容**：
- [ ] 对比计划 vs 实际执行
- [ ] 滑点分析
- [ ] 纪律分计算算法
- [ ] 行为统计报表

---

#### 4. Playbook Auto-Trading（自动交易剧本）

**现状**：无自动化

**需要实现**：
```python
# 建议新增: libs/playbook/engine.py

class PlaybookRule:
    name: str
    condition: Callable[[MarketCondition, PortfolioState], bool]
    action: Callable[[], TradeProposal]
    risk_limits: RiskLimits

class PlaybookEngine:
    rules: List[PlaybookRule]
    
    def evaluate_rules(self) -> List[TradeProposal]:
        # 扫描所有规则，返回触发的交易建议
        ...
    
    def auto_execute(
        self,
        proposal: TradeProposal,
        gate_result: GateResult,
    ) -> bool:
        # 在护栏内自动执行
        if gate_result.allowed and not gate_result.requires_ack:
            return self.execute(proposal)
        return False
```

**示例规则**：
- VIX > 30 时自动减仓 20%
- 持仓亏损 > 10% 时自动止损
- 现金 > 30% 且市场大跌时自动抄底（定投）

---

## 🎯 优先级建议

### P0 - 核心缺失（影响使用）
1. **Evidence Pack Builder**
   - 将分散的数据源统一打包
   - 为 AI 提供结构化上下文
   
2. **Order Planner 基础版**
   - 至少支持限价单 + 止损
   - 大单分拆（避免冲击成本）

### P1 - 体验提升
3. **Post-Trade Audit 基础版**
   - 记录计划 vs 实际
   - 简单纪律分计算

4. **Playbook 1-2个规则**
   - 自动止损
   - VIX 风控

### P2 - 高级功能
5. **完整 TWAP/VWAP 执行**
6. **行为统计可视化**
7. **AI 驱动的 Playbook 优化**

---

## 💡 下一步实施建议

如果继续开发，建议按此顺序：

1. **先补 Evidence Pack**（1-2天）
   - 打通数据链路
   - 让 AI 有完整上下文

2. **再加 Order Planner**（2-3天）
   - 基础限价 + 止损
   - 避免大额订单冲击市场

3. **最后 Post-Trade Audit**（1-2天）
   - 闭环交易流程
   - 积累行为数据

这样整个 Pre-Trade → Trade → Post-Trade 链路就完整了。
