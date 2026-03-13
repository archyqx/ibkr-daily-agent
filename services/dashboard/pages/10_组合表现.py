"""组合表现页面 - NAV 追踪与回撤分析。

功能:
- NAV 曲线图
- 回撤历史图
- 峰值追踪
- 恢复进度可视化
- 统计信息卡片
"""

# pyright: reportMissingImports=false

import logging
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import yaml  # noqa: E402
from services.dashboard.utils.account_utils import (  # noqa: E402
    render_global_account_selector,
    render_real_account_watermark_if_needed,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="组合表现", page_icon="📈", layout="wide")

render_real_account_watermark_if_needed()

st.title("📈 组合表现")
st.markdown("组合净值追踪与回撤分析 - 实时监控股值表现")

selected_account = render_global_account_selector()

st.markdown("---")


@st.cache_data(ttl=60)
def load_config() -> dict:
    """加载配置。"""
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


@st.cache_data(ttl=30)
def get_nav_history(account_id: str, days: int = 90) -> list:
    """获取 NAV 历史记录。"""
    try:
        from libs.db import repo as db_repo

        records = db_repo.get_nav_history(account_id, days=days, limit=1000)
        return records
    except Exception as e:
        logger.error(f"获取 NAV 历史失败：{e}")
        return []


@st.cache_data(ttl=30)
def get_latest_nav(account_id: str) -> dict:
    """获取最新 NAV 记录。"""
    try:
        from libs.db import repo as db_repo

        record = db_repo.get_latest_nav_record(account_id)
        return record
    except Exception as e:
        logger.error(f"获取最新 NAV 失败：{e}")
        return {}


# ==================== 侧边栏设置 ====================
with st.sidebar:
    st.markdown("### 显示设置")

    days = st.slider("显示天数", min_value=7, max_value=365, value=90)

    st.markdown("---")
    st.markdown("**说明**:")
    st.markdown("数据来自数据库中的 nav_records 表")

# ==================== 加载数据 ====================
if selected_account:
    nav_history = get_nav_history(selected_account, days=days)
    latest_nav = get_latest_nav(selected_account)
else:
    nav_history = []
    latest_nav = {}

# ==================== 当前状态 ====================
st.subheader("📊 当前状态")

account_snapshot = None
positions_snapshot = []
error_msg = None

if selected_account:
    try:
        from services.dashboard.utils.ibkr_connection import (
            get_account_snapshot_cached,
            get_positions_cached,
        )

        account_snapshot = get_account_snapshot_cached(selected_account, ttl_seconds=60)
        positions_snapshot = get_positions_cached(selected_account, ttl_seconds=60)
    except Exception as e:
        error_msg = str(e)
        logger.error(f"获取账户快照失败：{e}")

if account_snapshot:
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "当前净值",
            f"${account_snapshot.get('net_liquidation', 0):,.2f}",
        )

    with col2:
        st.metric("可用资金", f"${account_snapshot.get('available_funds', 0):,.2f}")

    with col3:
        st.metric("持仓市值", f"${account_snapshot.get('gross_position_value', 0):,.2f}")

    with col4:
        pnl = account_snapshot.get("unrealized_pnl", 0)
        pnl_str = f"+${pnl:,.2f}" if pnl >= 0 else f"-${abs(pnl):,.2f}"
        st.metric("未实现盈亏", pnl_str)

    if not nav_history:
        now_ts = datetime.now()
        nav_val = float(account_snapshot.get("net_liquidation", 0))
        nav_history = [
            {
                "timestamp": now_ts,
                "nav": nav_val,
                "peak_nav": nav_val,
                "drawdown": 0.0,
            }
        ]
elif latest_nav:
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "当前净值",
            f"${latest_nav.get('nav', 0):,.2f}",
            delta=f"{latest_nav.get('nav', 0) - latest_nav.get('peak_nav', 0):,.2f}",
        )

    with col2:
        st.metric("峰值净值", f"${latest_nav.get('peak_nav', 0):,.2f}", delta="历史最高")

    with col3:
        current_dd = latest_nav.get("drawdown", 0)
        st.metric("当前回撤", f"{current_dd * 100:.2f}%", delta=f"{current_dd * 100:.2f}%")

    with col4:
        recovery = 1.0 - (current_dd / max(latest_nav.get("drawdown", 0.001), 0.001))
        st.metric("恢复进度", f"{recovery * 100:.1f}%", delta="离峰值恢复")
else:
    if error_msg:
        st.warning(f"⚠️ 获取数据失败: {error_msg}")
    elif not selected_account:
        st.info("请先选择账户")
    else:
        st.info("暂无数据。请确保 IBKR Gateway 已连接。")

# ==================== 持仓明细 ====================
if positions_snapshot and len(positions_snapshot) > 0:
    st.markdown("---")
    st.subheader("📊 持仓明细")

    pos_data = []
    for p in positions_snapshot:
        pos_data.append(
            {
                "标的": p.get("symbol", "-"),
                "数量": p.get("quantity", 0),
                "成本价": f"${p.get('avg_cost', 0):.2f}",
                "市价": f"${p.get('market_price', 0):.2f}",
                "市值": f"${p.get('market_value', 0):,.2f}",
                "未实现盈亏": f"${p.get('unrealized_pnl', 0):,.2f}",
                "类型": p.get("asset_class", "-"),
            }
        )

    if pos_data:
        st.dataframe(pd.DataFrame(pos_data), use_container_width=True, hide_index=True)

st.markdown("---")

# ==================== NAV 曲线 ====================
st.subheader("📈 NAV 走势")

if nav_history:
    # 转换为 DataFrame
    df = pd.DataFrame(nav_history)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    # 绘图
    chart_data = df.set_index("timestamp")[["nav", "peak_nav"]]

    st.line_chart(chart_data, x_label="时间", y_label="净值 (USD)", height=400)

    # 详细统计
    st.markdown("#### 详细统计")

    col1, col2, col3 = st.columns(3)

    with col1:
        nav_change = df["nav"].iloc[-1] - df["nav"].iloc[0] if len(df) > 1 else 0
        nav_change_pct = (
            (nav_change / df["nav"].iloc[0] * 100) if len(df) > 1 and df["nav"].iloc[0] > 0 else 0
        )

        st.metric(f"{days}天收益", f"${nav_change:,.2f}", delta=f"{nav_change_pct:.2f}%")

    with col2:
        max_dd = df["drawdown"].max()
        st.metric(f"{days}天最大回撤", f"{max_dd * 100:.2f}%", delta="最大跌幅")

    with col3:
        avg_nav = df["nav"].mean()
        st.metric(f"{days}天平均净值", f"${avg_nav:,.2f}", delta="平均水平")
else:
    st.info(f"暂无{days}天内的 NAV 数据")

st.markdown("---")

# ==================== 回撤分析 ====================
st.subheader("📉 回撤分析")

if nav_history:
    df = pd.DataFrame(nav_history)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    # 回撤曲线
    st.markdown("#### 回撤走势")
    dd_chart = df.set_index("timestamp")[["drawdown"]]
    st.area_chart(
        dd_chart * 100,  # 转换为百分比
        x_label="时间",
        y_label="回撤 (%)",
        height=300,
    )

    # 回撤统计
    st.markdown("#### 回撤统计")

    max_dd = df["drawdown"].max()
    avg_dd = df["drawdown"].mean()
    current_dd = df["drawdown"].iloc[-1] if len(df) > 0 else 0

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("最大回撤", f"{max_dd * 100:.2f}%")

    with col2:
        st.metric("平均回撤", f"{avg_dd * 100:.2f}%")

    with col3:
        st.metric("当前回撤", f"{current_dd * 100:.2f}%")

    # 回撤天数统计
    st.markdown("#### 回撤天数分布")

    severe_dd_days = len(df[df["drawdown"] >= 0.20])  # ≥20% 回撤
    moderate_dd_days = len(df[(df["drawdown"] >= 0.10) & (df["drawdown"] < 0.20)])  # 10-20%
    mild_dd_days = len(df[(df["drawdown"] > 0) & (df["drawdown"] < 0.10)])  # 0-10%
    no_dd_days = len(df[df["drawdown"] == 0])  # 无回撤

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("严重 (≥20%)", f"{severe_dd_days}天")

    with col2:
        st.metric("中等 (10-20%)", f"{moderate_dd_days}天")

    with col3:
        st.metric("轻微 (0-10%)", f"{mild_dd_days}天")

    with col4:
        st.metric("无回撤", f"{no_dd_days}天")
else:
    st.info("暂无回撤数据")

st.markdown("---")

# ==================== 数据导出 ====================
st.subheader("💾 数据导出")

if nav_history:
    df = pd.DataFrame(nav_history)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    csv = df.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="📥 下载 CSV",
        data=csv,
        file_name=f"nav_history_{selected_account}_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
        use_container_width=True,
    )
else:
    st.info("无数据可导出")
