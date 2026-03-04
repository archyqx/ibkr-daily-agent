# 阶段 1 (P0) 实施清单

**版本**: v0.1.0 → v0.1.1  
**目标**: 修复 Critical 断点，打通主链路  
**工时**: 8.5 人天  
**状态**: 📋 待执行

---

## ✅ 任务清单

### **Task 1.1: 修复 dna_compliance.py Bug A/B** (0.5d)

**问题**:
- Bug A: 持仓构建与 gates.py 定义不一致
- Bug B: `datetime` 未导入导致 NameError

**修复**:
```python
# libs/execution/dna_compliance.py

# Fix 1: 添加 datetime 导入
from datetime import datetime  # ← 添加这行

# Fix 2: 修复持仓构建（对齐 gates.py 的 Position 定义）
from libs.policy.gates import PortfolioSnapshot  # ← 正确导入

# 在 check_order() 方法中：
positions = [
    PortfolioSnapshot.Position(
        symbol=p.get("symbol", ""),
        notional=p.get("market_value", 0),
        pct=(p.get("market_value", 0) / nav * 100) if nav > 0 else 0,
        sector=p.get("sector"),
        beta=p.get("beta"),
    )
    for p in current_positions
]
```

**验收**:
- [ ] `python -c "from libs.execution.dna_compliance import DNAComplianceService"` 无报错
- [ ] `generate_compliance_report()` 可正常调用
- [ ] 单元测试通过

---

### **Task 1.2: 实现 max_gross_exposure 校验** (0.5d)

**问题**: `max_gross_exposure_pct` 有字段但无实现

**修复**:
```python
# libs/policy/gates.py

def check_gross_exposure(
    policy: Policy,
    proposal: TradeProposal,
    snapshot: PortfolioSnapshot,
) -> GateResult:
    """检查总暴露限制。"""
    constraints = policy.dna.constraints
    
    # 计算当前总暴露（所有多头仓位）
    current_gross = sum(p.notional for p in snapshot.positions if p.notional > 0)
    
    # 计算新订单的暴露
    new_exposure = proposal.size_value if proposal.side == "buy" else 0
    
    # 总暴露 = 当前 + 新增
    total_gross = current_gross + new_exposure
    
    # 总暴露限制（相对于 NAV）
    gross_limit = (constraints.max_gross_exposure_pct / 100.0) * snapshot.nav
    
    if total_gross > gross_limit:
        return GateResult(
            allowed=False,
            hard_blocks=[
                f"总暴露超限：{total_gross/snapshot.nav*100:.1f}% > {constraints.max_gross_exposure_pct}%"
            ],
        )
    
    return GateResult(allowed=True)
```

**验收**:
- [ ] 总暴露超限时硬阻断
- [ ] 单元测试覆盖

---

### **Task 1.3: 实现 max_net_exposure 校验** (0.5d)

**问题**: `max_net_exposure_pct` 仅间接用于现金比推断

**修复**:
```python
# libs/policy/gates.py

def check_net_exposure(
    policy: Policy,
    proposal: TradeProposal,
    snapshot: PortfolioSnapshot,
) -> GateResult:
    """检查净暴露限制。"""
    constraints = policy.dna.constraints
    
    # 计算当前净暴露（多头 - 空头）
    current_long = sum(p.notional for p in snapshot.positions if p.notional > 0)
    current_short = sum(abs(p.notional) for p in snapshot.positions if p.notional < 0)
    current_net = current_long - current_short
    
    # 计算新订单的净暴露影响
    if proposal.side == "buy":
        new_net = proposal.size_value
    else:
        new_net = -proposal.size_value
    
    # 净暴露 = 当前 + 新增
    total_net = current_net + new_net
    
    # 净暴露限制（相对于 NAV）
    net_limit = (constraints.max_net_exposure_pct / 100.0) * snapshot.nav
    
    if abs(total_net) > net_limit:
        return GateResult(
            allowed=False,
            hard_blocks=[
                f"净暴露超限：{total_net/snapshot.nav*100:.1f}% > {constraints.max_net_exposure_pct}%"
            ],
        )
    
    return GateResult(allowed=True)
```

**验收**:
- [ ] 净暴露超限时硬阻断
- [ ] 单元测试覆盖

---

### **Task 1.4: 实现财报窗口校验** (0.5d)

**问题**: `earnings_within_days` 永远返回 None

**修复**:
```python
# libs/policy/gates.py
# 需要集成财报数据源（如 OpenBB 或 yfinance）

def check_earnings_window(
    symbol: str,
    days_window: int = 5,
) -> tuple[bool, str | None]:
    """检查是否在财报窗口期内。
    
    Returns:
        (in_window, message): 是否在窗口期，及提示信息
    """
    try:
        from libs.data_services_domain.openbb_adapter import OpenBBAdapter
        adapter = OpenBBAdapter()
        
        # 获取财报日期
        earnings_data = adapter.get_earnings_calendar(symbol)
        if not earnings_data:
            return False, None
        
        next_earnings = earnings_data[0].date  # 最近一次财报
        today = datetime.now().date()
        days_until = (next_earnings - today).days
        
        # 检查是否在窗口期内
        if 0 <= days_until <= days_window:
            return True, f"财报发布前{days_until}天"
        elif -days_window <= days_until < 0:
            return True, f"财报发布后{abs(days_until)}天"
        
        return False, None
        
    except Exception as e:
        # 获取失败时不阻断，仅警告
        return False, f"无法获取财报数据：{e}"


# 在 run_pretrade_gate() 中调用
def run_pretrade_gate(...) -> GateResult:
    # ... 现有检查 ...
    
    # 财报窗口检查
    earnings_check = check_earnings_window(proposal.symbol)
    if earnings_check[0]:  # 在窗口期内
        if policy.pretrade_gate.earnings_block_hard:
            return GateResult(
                allowed=False,
                hard_blocks=[f"财报窗口期：{earnings_check[1]}"],
            )
        else:
            return GateResult(
                allowed=True,
                soft_blocks=[f"财报窗口期：{earnings_check[1]}"],
            )
```

**验收**:
- [ ] 财报窗口期内正确提醒/阻断
- [ ] 获取失败时不阻断（降级）
- [ ] 单元测试覆盖

---

### **Task 1.5: unknown 账户默认阻断** (0.5d)

**问题**: 账户类型映射缺失 → unknown → 规则全部跳过

**修复**:
```yaml
# configs/account_dna.yaml

# 添加账户类型映射
account_type_mapping:
  rules:
    - name: "模拟账户"
      account_id_pattern: "paper-*"
      account_type: "paper"
      priority: 10
    - name: "长线账户"
      account_id_pattern: "*LT*"
      account_type: "long_term"
      priority: 20
    - name: "短线账户"
      account_id_pattern: "*ST*"
      account_type: "short_term"
      priority: 30
  
  views:
    paper:
      display_name: "模拟账户"
      allowed_sides: ["buy", "sell"]
      max_beta: 1.5
      require_confirmation: true
    long_term:
      display_name: "长线账户"
      allowed_sides: ["buy", "sell", "rebalance"]
      max_beta: 0.8
      require_confirmation: false
    short_term:
      display_name: "短线账户"
      allowed_sides: ["buy", "sell"]
      max_beta: 1.5
      require_confirmation: true
    unknown:
      display_name: "未知账户"
      allowed_sides: []  # ← 空数组，不允许任何操作
      max_beta: 0
      require_confirmation: true
      block_by_default: true  # ← 默认阻断
```

```python
# libs/execution/dna_compliance.py

def check_order(...) -> ComplianceCheckResult:
    # ... 现有逻辑 ...
    
    # 解析账户类型
    account_info = self._account_mapper.resolve_account_type(account_id)
    view_config = account_info.view_config
    
    # unknown 账户阻断检查
    if account_info.account_type == "unknown":
        if view_config and getattr(view_config, 'block_by_default', False):
            return ComplianceCheckResult(
                order_id=order_id,
                symbol=symbol,
                side=side,
                quantity=quantity,
                passed=False,
                hard_blocks=["未知账户类型，拒绝交易（请先配置账户类型映射）"],
                recommendation="block",
                confidence=1.0,
            )
```

**验收**:
- [ ] unknown 账户拒绝交易
- [ ] 配置示例包含 paper-001 映射
- [ ] 单元测试覆盖

---

### **Task 1.6: Paper/Live 强校验** (1d)

**问题**: 无"配置模式 vs 实际连接模式"强校验

**修复**:
```python
# libs/broker/ibkr_adapter.py

from enum import Enum

class AccountMode(str, Enum):
    PAPER = "paper"
    LIVE = "live"

class IBKRAdapter:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 4002,
        client_id: int = 1,
        expected_mode: AccountMode = AccountMode.PAPER,  # ← 新增
        account_whitelist: list[str] | None = None,  # ← 新增
    ):
        self.expected_mode = expected_mode
        self.account_whitelist = account_whitelist
        self._actual_mode: AccountMode | None = None
    
    def connect(self) -> None:
        """连接 IBKR Gateway 并校验模式。"""
        # 现有连接逻辑...
        self._client.connect(port=self.port, clientId=self.client_id, host=self.host)
        
        # ✅ 新增：模式校验
        self._verify_account_mode()
        
        # ✅ 新增：账户白名单校验
        self._verify_account_whitelist()
    
    def _verify_account_mode(self) -> None:
        """校验实际连接模式与预期模式一致。"""
        try:
            # 通过账户 ID 前缀判断模式
            account_id = self._account_id
            
            is_paper = (
                account_id.startswith("D") or  # IBKR 模拟账户以 D 开头
                account_id.startswith("DU") or
                "paper" in account_id.lower()
            )
            
            self._actual_mode = AccountMode.PAPER if is_paper else AccountMode.LIVE
            
            # 模式不匹配时拒绝
            if self._actual_mode != self.expected_mode:
                raise ConnectionError(
                    f"账户模式不匹配！预期：{self.expected_mode.value}, "
                    f"实际：{self._actual_mode.value}, "
                    f"账户：{account_id}"
                )
            
            logger.info(f"账户模式校验通过：{self._actual_mode.value}")
            
        except Exception as e:
            logger.error(f"账户模式校验失败：{e}")
            self.disconnect()
            raise
    
    def _verify_account_whitelist(self) -> None:
        """校验账户在白名单中。"""
        if not self.account_whitelist:
            return  # 无白名单配置时跳过
        
        if self._account_id not in self.account_whitelist:
            raise ConnectionError(
                f"账户 {self._account_id} 不在白名单中！"
                f"允许的账户：{self.account_whitelist}"
            )
```

**环境变量配置**:
```bash
# .env
IBKR_EXPECTED_MODE=paper
IBKR_ACCOUNT_WHITELIST=paper-001,DU1234567
```

**验收**:
- [ ] 模式不匹配时拒绝连接
- [ ] 账户不在白名单时拒绝连接
- [ ] 日志清晰记录校验结果
- [ ] 单元测试覆盖

---

### **Task 1.7: Dashboard 全局 LIVE 横幅** (0.5d)

**问题**: Dashboard 无全局实盘高亮警示

**修复**:
```python
# services/dashboard/app.py

def main():
    st.set_page_config(
        page_title="IBKR Daily Agent",
        page_icon="📊",
        layout="wide",
    )
    
    # ✅ 新增：加载账户模式
    from libs.settings import get_settings
    settings = get_settings()
    is_live = settings.ibkr_mode == "live"
    
    # ✅ 新增：全局 LIVE 横幅
    if is_live:
        st.error("""
        ### ⚠️  LIVE TRADING MODE - 实盘交易模式
        **当前连接到 IBKR 实盘账户，所有订单将真实执行！**
        
        请确认：
        - ✅ 已充分了解交易风险
        - ✅ 已设置合理的风险限额
        - ✅ 已启用二次确认
        """)
        st.markdown("---")
    
    # 现有侧边栏
    with st.sidebar:
        # ✅ 新增：模式徽章
        if is_live:
            st.markdown("### 🔴 LIVE")
        else:
            st.markdown("### 🟢 PAPER")
        
        # 现有导航...
```

**验收**:
- [ ] Live 模式时红色横幅醒目显示
- [ ] 侧边栏模式徽章清晰
- [ ] Paper 模式时不显示横幅

---

### **Task 1.8: Live 强制二次确认** (1d)

**问题**: `place_order()` 前无 live 强制二次确认

**修复**:
```python
# services/dashboard/pages/1_账户配置.py

# 添加 LIVE 确认配置
st.subheader("🔴 实盘交易安全")

if settings.ibkr_mode == "live":
    live_confirm_token = st.text_input(
        "实盘确认 Token",
        type="password",
        help="设置一个 Token，每次实盘下单前需要输入",
    )
    
    require_live_confirm = st.toggle(
        "启用实盘二次确认",
        value=True,
        help="Live 模式下强制启用",
    )
    
    if require_live_confirm and not live_confirm_token:
        st.warning("⚠️ 实盘模式必须设置确认 Token")
```

```python
# libs/execution/auto_control.py

class AutoTradingController:
    def __init__(self):
        self.live_confirm_token = os.getenv("LIVE_CONFIRM_TOKEN")
        self.require_live_confirm = self.live_confirm_token is not None
    
    def confirm_live_order(
        self,
        user_token: str,
        order_details: dict,
    ) -> bool:
        """确认实盘订单。
        
        Returns:
            bool: 是否确认通过
        """
        if not self.require_live_confirm:
            return True
        
        # Token 校验
        if user_token != self.live_confirm_token:
            return False
        
        # 记录审计日志
        self._log_live_confirmation(order_details)
        
        return True
    
    def _log_live_confirmation(self, order_details: dict) -> None:
        """记录实盘确认日志。"""
        logger.warning(f"LIVE ORDER CONFIRMED: {order_details}")
        # TODO: 写入 trade_audits 表
```

**验收**:
- [ ] Live 模式强制二次确认
- [ ] Token 校验正确
- [ ] 审计日志记录
- [ ] 单元测试覆盖

---

### **Task 1.9: Gate 结果持久化** (1d)

**问题**: Gate 评估有表无调用

**修复**:
```python
# libs/execution/dna_compliance.py

from libs.db import repo as db_repo
from libs.schemas import GateEvaluation

def check_order(...) -> ComplianceCheckResult:
    # ... 现有检查逻辑 ...
    
    # ✅ 新增：Gate 结果持久化
    gate_evaluation = GateEvaluation(
        gate_id=uuid4(),
        policy_version="v0.1.1",  # TODO: 从配置读取
        account_id=account_id,
        symbol=symbol,
        side=side,
        quantity=quantity,
        notional=quantity * price,
        passed=passed,
        hard_blocks=all_hard_blocks,
        soft_blocks=all_soft_blocks,
        triggered_at=datetime.now(timezone.utc),
    )
    
    try:
        db_repo.insert_gate_evaluation(gate_evaluation)
    except Exception as e:
        logger.error(f"Gate 评估入库失败：{e}")
        # 不阻断交易，仅记录错误
    
    return ComplianceCheckResult(...)
```

**验收**:
- [ ] 每次 Gate 检查都入库
- [ ] 失败时不阻断交易（降级）
- [ ] 数据库记录完整
- [ ] 单元测试覆盖

---

### **Task 1.10: Post-Trade 扫描** (2d)

**问题**: 订单执行后无合规复检

**修复**:
```python
# libs/scheduler/task_executor.py

def run_post_trade_scan() -> None:
    """执行交易后扫描。"""
    from libs.db import repo as db_repo
    from libs.execution.dna_compliance import get_dna_compliance_service
    from libs.schemas import PostTradeAudit
    
    task_store = RedisTaskStore()
    task = task_store.create_task(
        task_type="post_trade_scan",
        triggered_by="scheduler",
    )
    
    try:
        # 获取最近的成交记录
        fills = db_repo.get_recent_fills(hours=24)
        
        service = get_dna_compliance_service()
        audits = []
        
        for fill in fills:
            # 对每笔成交进行合规复检
            audit = PostTradeAudit(
                audit_id=uuid4(),
                order_id=fill.order_id,
                symbol=fill.symbol,
                side=fill.side,
                quantity=fill.quantity,
                price=fill.price,
                executed_at=fill.executed_at,
                
                # 复检项目
                gross_exposure_ok=True,  # TODO: 实际计算
                net_exposure_ok=True,
                position_limit_ok=True,
                earnings_window_ok=True,
                
                # 异常检测
                is_anomaly=False,
                anomaly_reasons=[],
                
                # 纪律评分
                discipline_score=1.0,
                
                scanned_at=datetime.now(timezone.utc),
            )
            audits.append(audit)
        
        # 批量入库
        for audit in audits:
            db_repo.insert_trade_audit(audit)
        
        task_store.update_task(
            task_id=task.task_id,
            status="completed",
            progress_pct=100.0,
            result_summary={"scanned_fills": len(fills)},
        )
        
        logger.info(f"Post-trade scan completed: {len(fills)} fills")
        
    except Exception as e:
        task_store.update_task(
            task_id=task.task_id,
            status="failed",
            error_message=str(e),
        )
        logger.error(f"Post-trade scan failed: {e}")
```

**验收**:
- [ ] 定时扫描最近 24 小时成交
- [ ] 合规复检项目完整
- [ ] 异常检测生效
- [ ] 审计结果入库
- [ ] 单元测试覆盖

---

## 📊 进度跟踪

| Task | 状态 | 开始日期 | 完成日期 | 备注 |
|------|------|----------|----------|------|
| 1.1 | 📋 待执行 | - | - | dna_compliance Bug 修复 |
| 1.2 | 📋 待执行 | - | - | max_gross_exposure |
| 1.3 | 📋 待执行 | - | - | max_net_exposure |
| 1.4 | 📋 待执行 | - | - | earnings_window |
| 1.5 | 📋 待执行 | - | - | unknown 账户阻断 |
| 1.6 | 📋 待执行 | - | - | Paper/Live 强校验 |
| 1.7 | 📋 待执行 | - | - | Dashboard LIVE 横幅 |
| 1.8 | 📋 待执行 | - | - | Live 二次确认 |
| 1.9 | 📋 待执行 | - | - | Gate 结果持久化 |
| 1.10 | 📋 待执行 | - | - | Post-Trade 扫描 |

---

## ✅ 阶段 1 验收标准

**必须全部满足才能打 tag v0.1.1**：

- [ ] 所有 10 个 Task 完成
- [ ] 单元测试通过率 100%
- [ ] 集成测试通过
- [ ] 模拟盘验证 24 小时无事故
- [ ] 代码审查通过
- [ ] 文档更新完成

---

**创建日期**: 2026-03-05  
**版本**: v0.1.0  
**下一阶段**: v0.1.1 (Phase 1 Complete)
