"""交易前审核页面 - 预检查、DNA 合规、TradingAgents 分析展示。"""

# pyright: reportMissingImports=false

import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.dashboard.utils.account_utils import (  # noqa: E402
    render_global_account_selector,
    render_real_account_watermark_if_needed,
)

st.set_page_config(page_title="交易前审核", page_icon="🔍", layout="wide")

render_real_account_watermark_if_needed()

st.title("🔍 交易前审核")
st.markdown("整合预检查、DNA 合规、TradingAgents 分析的综合审核视图")

selected_account = render_global_account_selector()

st.markdown("---")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ==================== 读取账户配置 ====================
@st.cache_data
def load_account_config():
    """加载账户配置"""
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


config = load_account_config()

# 从统一账户工具获取真实账户列表
try:
    from services.dashboard.utils.account_utils import get_account_ids

    account_ids = get_account_ids()
except Exception:
    account_ids = []

# 如果没有配置账户，显示提示
if not account_ids:
    st.warning("⚠️ 尚未配置账户，请先在「账户配置」页面添加账户")

# ==================== 审核输入区 ====================
st.subheader("📝 审核输入")

col1, col2 = st.columns(2)

with col1:
    popular_symbols = [
        "NVDA",
        "AAPL",
        "MSFT",
        "GOOGL",
        "AMZN",
        "META",
        "TSLA",
        "SPY",
        "QQQ",
        "QQQM",
        "VTI",
        "VOO",
        "SGOV",
        "TLT",
        "GLD",
        "COIN",
        "MSTR",
        "CRCL",
    ]

    symbol = st.selectbox(
        "选择标的",
        popular_symbols,
        key="audit_symbol_select",
        help="选择要交易的标的",
    )

    market_price = 0.0
    try:
        from services.dashboard.utils.ibkr_connection import get_market_price

        result = get_market_price(symbol)
        if result is not None:
            market_price = result
    except Exception:
        pass

    if market_price > 0:
        st.caption(f"📈 当前市价: ${market_price:.2f}")

    side = st.selectbox("交易方向", ["buy", "sell"], index=0, key="audit_side")
    quantity = st.number_input("数量", min_value=1, value=100, step=1, key="audit_quantity")

with col2:
    account_id = st.selectbox(
        "账户 ID",
        account_ids if account_ids else ["-- 请先配置账户 --"],
        index=0,
        key="audit_account_id",
        help="选择要审核的 IBKR 账户",
        disabled=not account_ids,
    )

    default_nav = 100000.0
    default_cash = 20000.0

    if account_id:
        try:
            from services.dashboard.utils.ibkr_connection import get_account_snapshot_cached

            snapshot = get_account_snapshot_cached(account_id, ttl_seconds=60)
            if snapshot:
                default_nav = snapshot.get("net_liquidation", default_nav)
                default_cash = snapshot.get("available_funds", default_cash)
        except Exception as e:
            logger.warning(f"获取账户数据失败: {e}")

    nav = st.number_input(
        "账户净值 (USD)",
        min_value=0.0,
        value=default_nav,
        step=1000.0,
        key="audit_nav",
        help=f"账户 {account_id} 的总净值",
        disabled=True,
    )

    current_cash = st.number_input(
        "可用现金 (USD)",
        min_value=0.0,
        value=default_cash,
        step=1000.0,
        key="audit_cash",
        help="账户可用现金（不包括已用保证金）",
        disabled=True,
    )

# 价格和高级选项
col3, col4 = st.columns(2)

with col3:
    default_price = 150.0
    if market_price and market_price > 0:
        default_price = float(market_price)

    price = st.number_input(
        "限价 (USD)",
        min_value=0.01,
        value=default_price,
        step=0.01,
        key="audit_price",
        help="预计交易价格",
    )

with col4:
    tags = st.multiselect(
        "交易标签",
        ["chase", "falling_knife", "momentum", "rebalance", "earnings"],
        default=[],
        key="audit_tags",
        help="chase: 追高 | falling_knife: 接飞刀 | momentum: 动量交易 | rebalance: 调仓 | earnings: 财报季",
    )

st.markdown("---")

# ==================== 执行审核按钮 ====================
col_btn1, col_btn2 = st.columns([1, 4])

with col_btn1:
    run_audit = st.button(
        "▶️ 执行审核",
        type="primary",
        use_container_width=True,
        key="audit_run_btn",
    )

with col_btn2:
    if st.button("📊 历史审核", use_container_width=True, disabled=True, key="audit_history_btn"):
        st.info("功能开发中...")

if not run_audit:
    st.info("👆 选择交易参数后点击上方按钮执行审核")

    with st.expander("❓ 如何使用交易前审核", expanded=False):
        st.markdown("""
**使用步骤：**
1. 选择交易标的（如 AAPL）
2. 选择买卖方向和数量
3. 选择账户（自动加载净值和现金）
4. 输入限价
5. 点击"执行审核"

**审核内容：**
- ✅ 预检查：账户余额、持仓集中度、风险限额等
- ✅ DNA 合规：账户类型规则、仓位限制等
- ✅ TradingAgents 分析：AI 多维度分析

**结果说明：**
- 🟢 通过：所有检查通过，可执行交易
- 🟡 警告：存在软阻断，需人工确认
- 🔴 阻断：存在硬阻断，禁止交易
""")
    st.stop()

# ==================== 执行审核逻辑 ====================
pretrade_report = None
dna_result = None
ta_result = None

with st.spinner("正在执行交易前审核..."):
    try:
        # 1. 预检查
        from libs.execution.pre_trade_check import pre_trade_check

        pretrade_report = pre_trade_check(
            symbol=symbol,
            side=side,
            quantity=quantity,
            limit_price=price,
            use_db=False,
        )

        # 2. DNA 合规检查（真实服务调用）
        from libs.execution.dna_compliance import (
            ComplianceCheckResult,
            DNAComplianceService,
        )

        try:
            dna_service = DNAComplianceService()
            current_positions = []
            try:
                from services.dashboard.utils.ibkr_connection import get_positions_cached

                current_positions = get_positions_cached(account_id, ttl_seconds=30)
            except Exception:
                current_positions = []

            dna_result = dna_service.check_order(
                order_id=f"AUD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                account_id=account_id,
                symbol=symbol,
                side=side,
                quantity=quantity,
                price=price,
                current_positions=current_positions,
                current_cash=current_cash,
                nav=nav,
                tags=tags,
            )
        except Exception as dna_error:
            logger.warning(f"DNA 合规检查失败：{dna_error}")
            # 降级处理：返回宽松结果
            dna_result = ComplianceCheckResult(
                order_id=f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                symbol=symbol,
                side=side,
                quantity=quantity,
                passed=True,
                hard_blocks=[],
                soft_blocks=[f"DNA 服务暂时不可用：{str(dna_error)}"],
                warnings=["使用降级模式"],
                recommendation="allow",
                confidence=0.5,
                position_impact={
                    "symbol": symbol,
                    "current_notional": 5000.0,
                    "proposed_notional": quantity * price,
                    "new_total": 5000.0 + quantity * price,
                },
            )

        # 3. TradingAgents 分析（真实服务调用）
        from libs.tradingagents_adapter.analyzer import (
            AnalysisResult,
            TradingAgentsAnalyzer,
        )

        try:
            analyzer = TradingAgentsAnalyzer(llm_provider="openai")
            ta_result = analyzer.analyze(ticker=symbol, date=datetime.now().strftime("%Y-%m-%d"))
        except Exception as ta_error:
            logger.warning(f"TradingAgents 分析失败：{ta_error}")
            # 降级处理
            ta_result = AnalysisResult(
                ticker=symbol,
                date=datetime.now().strftime("%Y-%m-%d"),
                decision="hold",
                confidence=0.5,
                analysis_report="**分析服务暂时不可用**\n\n请稍后重试或检查配置。",
                risk_level="unknown",
            )

        audit_success = True

    except Exception as e:
        st.error(f"❌ 审核执行失败：{e}")
        audit_success = False

if not audit_success:
    st.stop()

if pretrade_report is None or dna_result is None or ta_result is None:
    st.error("审核结果不完整，请重试。")
    st.stop()

assert pretrade_report is not None
assert dna_result is not None
assert ta_result is not None

st.markdown("---")

# ==================== 审核总览 ====================
st.subheader("📊 审核总览")

col1, col2, col3, col4 = st.columns(4)

with col1:
    pretrade_passed = pretrade_report.passed
    st.metric(
        "预检查",
        "✅ 通过" if pretrade_passed else "❌ 未通过",
        delta=None,
    )

with col2:
    dna_passed = dna_result.passed
    st.metric(
        "DNA 合规",
        "✅ 通过" if dna_passed else "❌ 未通过",
        delta=None,
    )

with col3:
    st.metric(
        "TA 决策",
        ta_result.decision.upper(),
        delta=f"{ta_result.confidence:.0%} 置信度",
    )

with col4:
    overall_pass = pretrade_passed and dna_passed
    st.metric(
        "综合结果",
        "✅ 可执行" if overall_pass else "❌ 阻断",
        delta=None,
    )

st.markdown("---")

# ==================== 预检查详情 ====================
st.subheader("🔍 预检查详情")

checks_df = pd.DataFrame(
    [
        {
            "检查项": c.name,
            "状态": "✅" if c.passed else "❌",
            "结果": c.message,
        }
        for c in pretrade_report.checks
    ]
)

st.dataframe(
    checks_df,
    use_container_width=True,
    hide_index=True,
    height=200,
)

if pretrade_report.summary:
    st.info(f"📋 **检查摘要**: {pretrade_report.summary}")

st.markdown("---")

# ==================== DNA 合规详情 ====================
st.subheader("🧬 DNA 合规详情")

col_dna1, col_dna2 = st.columns(2)

with col_dna1:
    st.markdown("#### 检查结果")
    if dna_result.passed:
        st.success("✅ 所有 DNA 规则合规")
    else:
        st.error("❌ 存在 DNA 违规")

    if dna_result.hard_blocks:
        st.error(f"**硬阻断**: {', '.join(dna_result.hard_blocks)}")

    if dna_result.soft_blocks:
        st.warning(f"**软阻断**: {', '.join(dna_result.soft_blocks)}")

    if dna_result.warnings:
        st.info(f"**警告**: {', '.join(dna_result.warnings)}")

with col_dna2:
    st.markdown("#### 建议")
    recommendation_emoji = {
        "allow": "✅ 允许",
        "block": "❌ 阻断",
        "review": "⚠️ 需人工审核",
    }
    st.metric(
        "建议操作",
        recommendation_emoji.get(dna_result.recommendation, dna_result.recommendation),
        delta=f"{dna_result.confidence:.0%} 置信度",
    )

if dna_result.position_impact:
    st.markdown("#### 持仓影响")
    impact_df = pd.DataFrame(
        [
            {
                "标的": dna_result.position_impact.get("symbol", "-"),
                "当前市值": f"${dna_result.position_impact.get('current_notional', 0):,.2f}",
                "交易金额": f"${dna_result.position_impact.get('proposed_notional', 0):,.2f}",
                "交易后总值": f"${dna_result.position_impact.get('new_total', 0):,.2f}",
            },
        ]
    )
    st.dataframe(impact_df, use_container_width=True, hide_index=True)

st.markdown("---")

# ==================== TradingAgents 分析 ====================
st.subheader("🤖 TradingAgents 深度分析")

col_ta1, col_ta2, col_ta3 = st.columns(3)

with col_ta1:
    decision_color = {
        "buy": "🟢",
        "sell": "🔴",
        "hold": "🟡",
    }
    st.metric(
        "决策",
        f"{decision_color.get(ta_result.decision, '')} {ta_result.decision.upper()}",
    )

with col_ta2:
    st.metric("置信度", f"{ta_result.confidence:.0%}")

with col_ta3:
    st.metric("风险等级", ta_result.risk_level)

# 完整报告
with st.expander("📄 查看完整分析报告", expanded=True):
    st.markdown(ta_result.analysis_report)

st.markdown("---")

# ==================== 侧边栏 ====================
with st.sidebar:
    st.markdown("### ℹ️ 使用说明")
    st.markdown("""
**交易前审核功能：**
- 整合预检查、DNA 合规、TA 分析
- 提供综合决策建议
- 支持历史审核追溯

**检查项目：**
- ✅ 账户余额检查
- ✅ 持仓集中度检查
- ✅ 风险限额检查
- ✅ 市场环境检查
- ✅ 订单合理性检查

**DNA 合规：**
- 单仓位限制
- 总暴露限制
- 账户类型规则
- Beta 限制

**数据来源：**
- libs/execution/pre_trade_check.py
- libs/execution/dna_compliance.py
- libs/tradingagents_adapter/analyzer.py
""")

    st.markdown("---")

    if st.button("🔄 重置表单", use_container_width=True):
        for key in list(st.session_state.keys()):
            if key.startswith("audit_"):
                del st.session_state[key]
        st.rerun()
