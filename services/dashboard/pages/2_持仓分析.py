"""持仓分析页面。"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta
import random

st.title("📊 持仓分析")
st.markdown("查看持仓详情、盈亏分析和趋势图表")

st.markdown("---")


# 模拟数据（实际应从 data_services API 获取）
@st.cache_data
def get_positions():
    return pd.DataFrame(
        {
            "symbol": ["QQQM", "SPY", "SGOV"],
            "quantity": [150, 60, 100],
            "avg_cost": [420.50, 580.00, 100.80],
            "current_price": [435.20, 595.50, 101.20],
            "market_value": [65280.00, 35730.00, 10120.00],
            "unrealized_pnl": [2205.00, 930.00, 40.00],
            "pnl_pct": [3.49, 2.67, 0.40],
            "sector": ["Technology", "Broad Market", "Fixed Income"],
        }
    )


@st.cache_data
def get_nav_history():
    dates = pd.date_range(end=datetime.now(), periods=30, freq="D")
    nav = [95000 + random.uniform(-2000, 2000) + i * 100 for i in range(30)]
    return pd.DataFrame({"date": dates, "nav": nav})


positions = get_positions()
nav_history = get_nav_history()

# 关键指标
col1, col2, col3, col4 = st.columns(4)

total_market_value = positions["market_value"].sum()
total_pnl = positions["unrealized_pnl"].sum()
total_pnl_pct = (total_pnl / (total_market_value - total_pnl)) * 100

with col1:
    st.metric("总持仓市值", f"${total_market_value:,.2f}")

with col2:
    st.metric("未实现盈亏", f"${total_pnl:,.2f}", f"{total_pnl_pct:.2f}%")

with col3:
    st.metric("持仓数量", len(positions))

with col4:
    top_holding = positions.loc[positions["market_value"].idxmax(), "symbol"]
    st.metric("最大持仓", top_holding)

st.markdown("---")

# 持仓表格
st.subheader("持仓明细")
st.dataframe(
    positions.style.format(
        {
            "avg_cost": "${:.2f}",
            "current_price": "${:.2f}",
            "market_value": "${:,.2f}",
            "unrealized_pnl": "${:,.2f}",
            "pnl_pct": "{:.2f}%",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

st.markdown("---")

# 图表区域
col1, col2 = st.columns(2)

with col1:
    st.subheader("持仓分布")
    fig_pie = px.pie(
        positions, values="market_value", names="symbol", title="按市值分布", hole=0.4
    )
    fig_pie.update_traces(textposition="inside", textinfo="percent+label")
    st.plotly_chart(fig_pie, use_container_width=True)

with col2:
    st.subheader("盈亏对比")
    fig_bar = px.bar(
        positions,
        x="symbol",
        y="unrealized_pnl",
        title="未实现盈亏",
        color="unrealized_pnl",
        color_continuous_scale="RdYlGn",
    )
    fig_bar.update_layout(showlegend=False)
    st.plotly_chart(fig_bar, use_container_width=True)

# 净资产趋势
st.subheader("净资产趋势（近30天）")

fig_line = go.Figure()
fig_line.add_trace(
    go.Scatter(
        x=nav_history["date"],
        y=nav_history["nav"],
        mode="lines+markers",
        name="净资产",
        line=dict(color="#1f77b4", width=2),
        marker=dict(size=4),
    )
)

fig_line.update_layout(
    xaxis_title="日期", yaxis_title="净资产 ($)", hovermode="x unified", height=400
)

st.plotly_chart(fig_line, use_container_width=True)

# 行业分布
st.subheader("行业分布")
sector_summary = positions.groupby("sector")["market_value"].sum().reset_index()

fig_sector = px.bar(
    sector_summary, x="sector", y="market_value", title="按行业分布", color="sector"
)
st.plotly_chart(fig_sector, use_container_width=True)
