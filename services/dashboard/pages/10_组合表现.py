"""组合表现页面 - NAV 追踪与回撤分析。

功能:
- NAV 曲线图
- 回撤历史图
- 峰值追踪
- 恢复进度可视化
- 统计信息卡片
"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
import logging

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd
import yaml

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="组合表现", page_icon="📈", layout="wide")

st.title("📈 组合表现")
st.markdown("组合净值追踪与回撤分析 - 实时监控股值表现")

st.markdown("---")


@st.cache_data(ttl=60)
def load_config() -> dict:
    """加载配置。"""
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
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


# ==================== 侧边栏账户选择 ====================
with st.sidebar:
    st.markdown("### 账户选择")

    config = load_config()

    # 从配置读取账户
    accounts_section = config.get("account_types", {})
    account_ids = []
    for account_type, account_config in accounts_section.items():
        if isinstance(account_config, dict) and "account_ids" in account_config:
            account_ids.extend(account_config["account_ids"])

    if not account_ids:
        account_ids = ["DU1234567", "U1234567"]

    selected_account = st.selectbox("选择账户", account_ids, index=0)

    days = st.slider("显示天数", min_value=7, max_value=365, value=90)

    st.markdown("---")
    st.markdown("**说明**:")
    st.markdown("数据来自数据库中的 nav_records 表")

# ==================== 加载数据 ====================
nav_history = get_nav_history(selected_account, days=days)
latest_nav = get_latest_nav(selected_account)

# ==================== 当前状态 ====================
st.subheader("📊 当前状态")

if latest_nav:
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "当前净值",
            f"${latest_nav.get('nav', 0):,.2f}",
            delta=f"{latest_nav.get('nav', 0) - latest_nav.get('peak_nav', 0):,.2f}",
        )

    with col2:
        st.metric(
            "峰值净值", f"${latest_nav.get('peak_nav', 0):,.2f}", delta="历史最高"
        )

    with col3:
        current_dd = latest_nav.get("drawdown", 0)
        st.metric(
            "当前回撤", f"{current_dd * 100:.2f}%", delta=f"{current_dd * 100:.2f}%"
        )

    with col4:
        recovery = 1.0 - (current_dd / max(latest_nav.get("drawdown", 0.001), 0.001))
        st.metric("恢复进度", f"{recovery * 100:.1f}%", delta="离峰值恢复")
else:
    st.info("暂无 NAV 数据。请确保组合追踪器已启用并记录数据。")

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
            (nav_change / df["nav"].iloc[0] * 100)
            if len(df) > 1 and df["nav"].iloc[0] > 0
            else 0
        )

        st.metric(
            f"{days}天收益", f"${nav_change:,.2f}", delta=f"{nav_change_pct:.2f}%"
        )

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
    moderate_dd_days = len(
        df[(df["drawdown"] >= 0.10) & (df["drawdown"] < 0.20)]
    )  # 10-20%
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
