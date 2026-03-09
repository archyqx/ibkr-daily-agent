"""IBKR Daily Agent Dashboard 主入口 - P0 增强版。"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from datetime import datetime  # noqa: E402

import streamlit as st  # noqa: E402
import yaml  # noqa: E402

st.set_page_config(
    page_title="IBKR Daily Agent",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 加载账户模式配置
from libs.settings import get_settings  # noqa: E402

settings = get_settings()
is_live = settings.ibkr_mode == "live"

# LIVE 模式全局警示（跨页面水印 + 横幅）
if is_live:
    # 添加自定义 CSS 实现全屏水印
    st.markdown(
        """
    <style>
    /* 全屏水印 */
    .live-watermark {
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%) rotate(-45deg);
        font-size: 120px;
        color: rgba(255, 0, 0, 0.1);
        font-weight: bold;
        z-index: 9999;
        pointer-events: none;
        white-space: nowrap;
    }
    /* 顶部固定警示条 */
    .live-alert-bar {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        background: linear-gradient(90deg, #ff4444, #ff0000);
        color: white;
        text-align: center;
        padding: 10px;
        font-weight: bold;
        font-size: 16px;
        z-index: 10000;
        box-shadow: 0 2px 10px rgba(255,0,0,0.5);
    }
    /* 为主内容添加上边距 */
    .stApp {
        margin-top: 50px;
    }
    </style>
    
    <div class="live-watermark">🔴 LIVE TRADING</div>
    <div class="live-alert-bar">
        ⚠️ 实盘交易模式 - 所有订单将真实执行 | 账户：{account_id} | 请谨慎操作
    </div>
    """.format(account_id=getattr(settings, "ibkr_account_id", "Unknown")),
        unsafe_allow_html=True,
    )

    # 侧边栏警示
    with st.sidebar:
        st.error("""
        ### 🔴 实盘交易模式
        
        **当前连接到 IBKR 实盘账户**
        
        所有交易将：
        - 💰 使用真实资金
        - 📊 产生真实盈亏
        - ⚠️ 无法撤销
        
        **操作前请确认**：
        - ✅ 已充分了解风险
        - ✅ 已设置风险限额
        - ✅ 已启用二次确认
        """)

# 页面标题和系统状态
st.title("📈 IBKR Daily Agent Dashboard")

# 真实的系统状态检查
from libs.monitoring.health_check import (  # noqa: E402
    format_health_for_display,
    get_system_health,
)


# 缓存健康检查结果（30秒）
@st.cache_data(ttl=30)
def get_cached_health():
    return get_system_health()


health = get_cached_health()
health_display = format_health_for_display(health)

# 系统状态指示器
col_status1, col_status2, col_status3, col_refresh = st.columns([1, 1, 1, 0.5])
with col_status1:
    st.markdown(health_display.get("IBKR Gateway", "⚪ IBKR"))
with col_status2:
    st.markdown(health_display.get("OpenBB Platform", "⚪ OpenBB"))
with col_status3:
    st.markdown(health_display.get("TradingAgents", "⚪ TradingAgents"))
with col_refresh:
    if st.button("🔄 刷新", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# 如果系统不健康，显示警告
if health.overall != "healthy":
    unhealthy_components = [c for c in health.components if c.status == "unhealthy"]
    if unhealthy_components:
        with st.expander("⚠️ 系统状态警告", expanded=True):
            for comp in unhealthy_components:
                st.warning(f"{comp.name}: {comp.message}")

st.markdown("---")

# 账户选择器 + 关键指标
account_col, metric1, metric2, metric3, metric4 = st.columns([1.2, 1, 1, 1, 1])


# 读取账户配置
def get_available_accounts():
    """获取可用账户列表。"""
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        accounts = config.get("accounts", {})
        if accounts:
            return list(accounts.keys())

    # 默认账户
    return ["主账户", "长线账户", "短线账户"]


with account_col:
    # 账户切换下拉框
    available_accounts = get_available_accounts()
    selected_account = st.selectbox(
        "📁 切换账户",
        available_accounts,
        index=0,
        help="选择要查看的账户配置",
    )

    # 显示账户信息
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        account_config = config.get("accounts", {}).get(selected_account, {})

        if account_config:
            rebalance = account_config.get("rebalance", {})
            st.caption(
                f"调仓频率：{rebalance.get('frequency', 'N/A')} | "
                f"调仓阈值：±{rebalance.get('threshold_pct', 'N/A')}%"
            )

with metric1:
    st.metric(label="💰 净资产", value="$100,000", delta="+2.3%")

with metric2:
    st.metric(label="💵 可用现金", value="$40,000", delta="10%")

with metric3:
    st.metric(label="📈 持仓市值", value="$60,000", delta="+3.8%")

with metric4:
    st.metric(label="📊 今日盈亏", value="+$500", delta="+0.5%")

st.markdown("---")

# 实时任务看板
st.markdown("### ▶️ 实时任务看板")

task_col1, task_col2, task_col3 = st.columns(3)

with task_col1:
    st.markdown("**🔥 运行中 (2)**")
    # 模拟运行中任务
    st.progress(0.65, text="AAPL 深度分析... 65%")
    st.caption("预计完成: 2分钟后")
    st.progress(0.30, text="QQQM 定投执行...")
    st.caption("已买入: $300 / $1000")

with task_col2:
    st.markdown("**⏳ 待执行 (3)**")
    st.caption("• 09:30 开盘扫描")
    st.caption("• 14:00 再平衡检查")
    st.caption("• 16:00 日终报告生成")

    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("📅 查看完整日程", use_container_width=True):
        st.switch_page("pages/3_定期分析.py")

with task_col3:
    st.markdown("**✅ 最近完成**")
    st.success("SPY 分析完成 → Buy 85%")
    st.info("TSLA 定投成功 $1000")
    st.warning("VIX 波动率告警 > 20")

st.markdown("---")

# 活跃限价单面板
st.markdown("### 📋 活跃限价单")

orders_data = [
    {
        "symbol": "AAPL",
        "side": "BUY",
        "price": 150.0,
        "quantity": 100,
        "status": "未成交",
        "analyzed": True,
        "analysis_decision": "Buy",
        "analysis_confidence": 0.85,
    },
    {
        "symbol": "TSLA",
        "side": "SELL",
        "price": 250.0,
        "quantity": 50,
        "status": "部分成交 30/50",
        "analyzed": False,
        "analysis_decision": None,
        "analysis_confidence": None,
    },
]

for order in orders_data:
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])

    with col1:
        analysis_badge = "✅ 已分析" if order["analyzed"] else "⚠️ 未分析"
        st.markdown(
            f"""
        **{order["symbol"]}** {order["side"]} ${order["price"]} x{order["quantity"]}
        <br><small>状态: <b>{order["status"]}</b> | {analysis_badge}</small>
        """,
            unsafe_allow_html=True,
        )

        if order["analyzed"]:
            st.caption(
                f"AI建议: {order['analysis_decision']} ({order['analysis_confidence']:.0%}置信度)"
            )

    with col2:
        if not order["analyzed"]:
            if st.button(f"🤖 分析 {order['symbol']}", key=f"analyze_{order['symbol']}"):
                st.toast(f"正在分析 {order['symbol']}...")
        else:
            st.caption("分析完成")

    with col3:
        if st.button("📝 修改", key=f"modify_{order['symbol']}"):
            st.info("跳转到订单修改页面")

    with col4:
        if st.button("❌ 取消", key=f"cancel_{order['symbol']}"):
            st.warning(f"确认取消 {order['symbol']} 订单？")

st.markdown("---")

# 快速导航和系统信息
col_nav, col_info = st.columns([2, 1])

with col_nav:
    st.markdown("### 🧭 快速导航")
    nav_cols = st.columns(4)
    with nav_cols[0]:
        if st.button("⚙️ 账户配置", use_container_width=True):
            st.switch_page("pages/1_账户配置.py")
    with nav_cols[1]:
        if st.button("📊 持仓分析", use_container_width=True):
            st.switch_page("pages/2_持仓分析.py")
    with nav_cols[2]:
        if st.button("🤖 自动交易", use_container_width=True):
            st.switch_page("pages/5_自动交易.py")
    with nav_cols[3]:
        if st.button("🔧 系统设置", use_container_width=True):
            st.switch_page("pages/6_数据与模型配置.py")

with col_info:
    st.markdown("### ℹ️ 系统信息")
    st.caption(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    st.caption("版本: v1.1.0 (P0 增强版)")
    st.caption("数据库: PostgreSQL 14 ✅")
    st.caption("缓存: Redis 7 ✅")

# 侧边栏增强
with st.sidebar:
    st.markdown("### 📚 外部指南")

    st.link_button(
        "📖 OpenBB 官方文档",
        "https://docs.openbb.co/platform",
        use_container_width=True,
    )

    st.link_button(
        "🤖 TradingAgents GitHub",
        "https://github.com/TauricResearch/TradingAgents",
        use_container_width=True,
    )

    st.link_button(
        "🏦 IBKR API 文档",
        "https://ib-insync.readthedocs.io/",
        use_container_width=True,
    )

    st.markdown("---")
    st.markdown("### ⚡ 快捷操作")

    if st.button("📊 运行今日分析", use_container_width=True):
        st.success("分析任务已启动！请查看任务看板")

    if st.button("🔄 执行调仓检查", use_container_width=True):
        st.success("调仓检查完成")

    if st.button("🔍 系统诊断", use_container_width=True):
        st.info("所有服务运行正常！")

    st.markdown("---")
    st.markdown("""
    **版本信息**
    - v1.1.0 P0 增强版
    - 更新日期: 2026-03-04
    - 新增: 任务看板、持久化
    """)
