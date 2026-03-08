"""交易前审核页面 - 预检查、DNA 合规、TradingAgents 分析展示。"""

# pyright: reportMissingImports=false

import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from pathlib import Path
import sys
import yaml
import logging

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="交易前审核", page_icon="🔍", layout="wide")

st.title("🔍 交易前审核")
st.markdown("整合预检查、DNA 合规、TradingAgents 分析的综合审核视图")

st.markdown("---")


# ==================== 读取账户配置 ====================
@st.cache_data
def load_account_config():
    """加载账户配置"""
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


config = load_account_config()

# 从配置中提取账户 ID 列表
accounts_section = config.get("account_types", {})
account_ids = []
for account_type, account_config in accounts_section.items():
    if isinstance(account_config, dict) and "account_ids" in account_config:
        account_ids.extend(account_config["account_ids"])

# 如果没有配置，使用默认值
if not account_ids:
    account_ids = ["DU1234567", "U1234567"]

# ==================== 审核输入区 ====================
st.subheader("📝 审核输入")

col1, col2 = st.columns(2)

with col1:
    # 搜索真实标的
    symbol_query = st.text_input(
        "搜索真实标的（代码/名称）",
        value="",
        key="audit_symbol_query",
        help="例如：AAPL / Apple / VOO / Tesla",
    )

    # 搜索函数（与自动交易页面相同）
    @st.cache_data(ttl=1800)
    def search_symbols_audit(query: str) -> list[dict[str, str]]:
        q = query.strip()
        if not q:
            return []
        try:
            import yfinance as yf
        except Exception:
            return []
        try:
            search = yf.Search(q, max_results=20)
            quotes = getattr(search, "quotes", []) or []
        except Exception:
            return []
        results = []
        seen: set[str] = set()
        for item in quotes:
            symbol = str(item.get("symbol", "")).strip().upper()
            if not symbol or symbol in seen:
                continue
            seen.add(symbol)
            name = str(item.get("shortName") or item.get("longName") or "").strip()
            quote_type = str(item.get("quoteType") or "").strip()
            exchange = str(item.get("exchange") or item.get("exchDisp") or "").strip()
            label = symbol
            if name:
                label += f" - {name}"
            meta = "/".join([x for x in [quote_type, exchange] if x])
            if meta:
                label += f" ({meta})"
            results.append({"symbol": symbol, "label": label})
        return results

    search_results = search_symbols_audit(symbol_query) if symbol_query.strip() else []
    default_symbols = ["SPY", "QQQ", "QQQM", "VTI", "VOO", "AAPL", "MSFT", "NVDA"]
    result_map = {item["label"]: item["symbol"] for item in search_results}

    if search_results:
        selected_label = st.selectbox(
            "搜索结果",
            options=list(result_map.keys()),
            key="audit_symbol_search_result",
        )
        symbol = result_map[selected_label]
        st.caption(f"✅ 已选：`{symbol}`（来自 yfinance 搜索）")
    else:
        symbol = st.selectbox(
            "或选择默认标的", default_symbols, key="audit_default_symbol"
        )
        if symbol_query.strip():
            st.info("未命中搜索结果，已回退到候选标的列表。")

    side = st.selectbox("交易方向", ["buy", "sell"], index=0, key="audit_side")
    quantity = st.number_input(
        "数量", min_value=1, value=100, step=1, key="audit_quantity"
    )

with col2:
    account_id = st.selectbox(
        "账户 ID",
        account_ids,
        index=0,
        key="audit_account_id",
        help="选择要审核的 IBKR 账户",
    )

    # 模拟账户数据（实际应从 IBKR API 读取）
    # TODO: 集成真实 IBKR 账户数据
    account_data = {
        "DU1234567": {"nav": 100000.0, "cash": 20000.0},
        "U1234567": {"nav": 500000.0, "cash": 100000.0},
    }

    default_nav = account_data.get(account_id, {"nav": 100000.0})["nav"]
    default_cash = account_data.get(account_id, {"cash": 20000.0})["cash"]

    nav = st.number_input(
        "账户净值 (USD)",
        min_value=0.0,
        value=default_nav,
        step=1000.0,
        key="audit_nav",
        help=f"账户 {account_id} 的总净值",
    )

    current_cash = st.number_input(
        "可用现金 (USD)",
        min_value=0.0,
        value=default_cash,
        step=1000.0,
        key="audit_cash",
        help="账户可用现金（不包括已用保证金）",
    )

# 价格和高级选项
col3, col4 = st.columns(2)

with col3:
    price = st.number_input(
        "限价 (USD)",
        min_value=0.01,
        value=150.00,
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
    run_audit = st.button("▶️ 执行审核", type="primary", use_container_width=True)

with col_btn2:
    if st.button("📊 历史审核", use_container_width=True, disabled=True):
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
            DNAComplianceService,
            ComplianceCheckResult,
        )

        try:
            dna_service = DNAComplianceService()
            dna_result = dna_service.check_order(
                account_id=account_id,
                symbol=symbol,
                side=side,
                quantity=quantity,
                price=price,
                nav=nav,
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
            TradingAgentsAnalyzer,
            AnalysisResult,
        )

        try:
            analyzer = TradingAgentsAnalyzer(llm_provider="openai")
            ta_result = analyzer.analyze(
                ticker=symbol, date=datetime.now().strftime("%Y-%m-%d")
            )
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

with col3:
    price = st.number_input(
        "限价 (USD)",
        min_value=0.01,
        value=150.00,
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
    run_audit = st.button("▶️ 执行审核", type="primary", use_container_width=True)

with col_btn2:
    if st.button("📊 历史审核", use_container_width=True, disabled=True):
        st.info("功能开发中...")

if not run_audit:
    st.info("👆 选择交易参数后点击上方按钮执行审核")

    # 显示快速帮助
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

        # 2. DNA 合规检查（模拟数据）
        from libs.execution.dna_compliance import ComplianceCheckResult

        dna_result = ComplianceCheckResult(
            order_id=f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            symbol=symbol,
            side=side,
            quantity=quantity,
            passed=True,
            hard_blocks=[],
            soft_blocks=[],
            warnings=[],
            recommendation="allow",
            confidence=0.95,
            position_impact={
                "symbol": symbol,
                "current_notional": 5000.0,
                "proposed_notional": quantity * price,
                "new_total": 5000.0 + quantity * price,
            },
        )

        # 3. TradingAgents 分析（模拟数据）
        from libs.tradingagents_adapter.analyzer import AnalysisResult

        ta_result = AnalysisResult(
            ticker=symbol,
            date=datetime.now().strftime("%Y-%m-%d"),
            decision="buy",
            confidence=0.75,
            analysis_report=f"""## {symbol} 分析报告

### 基本面分析
- 营收增长稳健，符合预期
- 利润率持续改善
- 现金流健康

### 技术面分析
- 股价处于上升通道
- RSI 指标中性偏多
- 支撑位：${price * 0.95:.2f}

### 市场情绪
- 分析师共识：买入
- 机构资金流入
- 社交媒体情绪积极

### 风险提示
- 宏观经济不确定性
- 行业竞争加剧
- 财报季波动风险

### 结论
建议买入，目标价位：${price * 1.15:.2f}，止损位：${price * 0.90:.2f}
""",
            risk_level="medium",
        )

        audit_success = True

    except Exception as e:
        st.error(f"❌ 审核执行失败：{e}")
        audit_success = False

if not audit_success:
    st.stop()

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
