"""持仓分析页面。"""

# pyright: reportMissingImports=false

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta
import random
from pathlib import Path
import yaml

from libs.broker.ibkr_adapter import IBKRAdapter
from libs.db.repo import latest_positions_snapshot
from libs.settings import get_settings
from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer

st.title("📊 持仓分析")
st.markdown("查看持仓详情、盈亏分析和趋势图表")

st.markdown("---")


@st.cache_data(ttl=30)
def get_positions():
    settings = get_settings()
    account_id = settings.ibkr_account_id
    host = settings.ibkr_gateway_host
    port = settings.ibkr_gateway_port
    client_id = settings.ibkr_client_id

    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        account_cfg = cfg.get("account", {})
        broker_cfg = account_cfg.get("broker", {}).get("ibkr", {})
        account_id = account_cfg.get("id", account_id)
        host = broker_cfg.get("gateway_host", host)
        port = broker_cfg.get("gateway_port", port)

    try:
        adapter = IBKRAdapter(host=host, port=int(port), client_id=int(client_id))
        adapter.connect()
        try:
            snaps = adapter.fetch_positions_snapshot(account_id=account_id)
        finally:
            adapter.disconnect()

        rows = []
        for p in snaps:
            market_value = float(p.market_value or 0)
            unrealized = float(p.unrealized_pnl or 0)
            cost_basis = market_value - unrealized
            pnl_pct = (unrealized / cost_basis) * 100 if cost_basis > 0 else 0.0
            rows.append(
                {
                    "symbol": p.symbol,
                    "quantity": float(p.quantity),
                    "avg_cost": float(p.avg_cost or 0),
                    "current_price": float(p.market_price or 0),
                    "market_value": market_value,
                    "unrealized_pnl": unrealized,
                    "pnl_pct": pnl_pct,
                    "sector": p.sector or "Unknown",
                }
            )
        return pd.DataFrame(rows), "ibkr-live"
    except Exception as live_error:
        try:
            if account_id:
                cached = latest_positions_snapshot(account_id)
            else:
                cached = []
            rows = []
            for p in cached:
                market_value = float(p.market_value or 0)
                unrealized = float(p.unrealized_pnl or 0)
                cost_basis = market_value - unrealized
                pnl_pct = (unrealized / cost_basis) * 100 if cost_basis > 0 else 0.0
                rows.append(
                    {
                        "symbol": p.symbol,
                        "quantity": float(p.quantity),
                        "avg_cost": float(p.avg_cost or 0),
                        "current_price": float(p.market_price or 0),
                        "market_value": market_value,
                        "unrealized_pnl": unrealized,
                        "pnl_pct": pnl_pct,
                        "sector": p.sector or "Unknown",
                    }
                )
            if rows:
                return pd.DataFrame(rows), f"db-fallback: {live_error}"
        except Exception:
            pass

    return pd.DataFrame(
        {
            "symbol": [],
            "quantity": [],
            "avg_cost": [],
            "current_price": [],
            "market_value": [],
            "unrealized_pnl": [],
            "pnl_pct": [],
            "sector": [],
        }
    ), "unavailable"


@st.cache_data
def get_nav_history():
    dates = pd.date_range(end=datetime.now(), periods=30, freq="D")
    nav = [95000 + random.uniform(-2000, 2000) + i * 100 for i in range(30)]
    return pd.DataFrame({"date": dates, "nav": nav})


positions, positions_source = get_positions()
nav_history = get_nav_history()

if positions_source.startswith("db-fallback"):
    st.warning("实时 IBKR 持仓获取失败，已回退到数据库快照。")
elif positions_source == "unavailable":
    st.info("当前无法获取实时/快照持仓，请检查账户与数据库连接。")


@st.cache_resource
def get_ta_analyzer() -> TradingAgentsAnalyzer:
    return TradingAgentsAnalyzer()


# 关键指标
col1, col2, col3, col4 = st.columns(4)

total_market_value = positions["market_value"].sum()
total_pnl = positions["unrealized_pnl"].sum()
cost_basis = total_market_value - total_pnl
total_pnl_pct = (total_pnl / cost_basis) * 100 if cost_basis > 0 else 0.0

with col1:
    st.metric("总持仓市值", f"${total_market_value:,.2f}")

with col2:
    st.metric("未实现盈亏", f"${total_pnl:,.2f}", f"{total_pnl_pct:.2f}%")

with col3:
    st.metric("持仓数量", len(positions))

with col4:
    top_holding = (
        positions.loc[positions["market_value"].idxmax(), "symbol"]
        if not positions.empty
        else "-"
    )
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

st.subheader("🧠 TradingAgents 分析")

symbol_options = positions["symbol"].tolist()
selected_symbol = (
    str(
        st.selectbox(
            "选择分析标的",
            options=symbol_options,
            index=0,
            disabled=not bool(symbol_options),
        )
    )
    if symbol_options
    else ""
)

col_ta_1, col_ta_2 = st.columns([1, 3])
with col_ta_1:
    run_ta = st.button(
        "运行 AI 分析",
        type="primary",
        use_container_width=True,
        disabled=not bool(symbol_options),
    )

with col_ta_2:
    st.caption("分析基于多代理框架，首次运行可能较慢。")

if not symbol_options:
    st.info("当前无持仓，无法执行 TradingAgents 分析。")
elif run_ta:
    with st.spinner(f"正在分析 {selected_symbol}..."):
        try:
            analyzer = get_ta_analyzer()
            result = analyzer.analyze(
                ticker=selected_symbol,
                date=datetime.now().strftime("%Y-%m-%d"),
            )

            st.success("分析完成")
            col_res_1, col_res_2, col_res_3 = st.columns(3)
            with col_res_1:
                st.metric("决策", result.decision.upper())
            with col_res_2:
                st.metric("置信度", f"{result.confidence:.2%}")
            with col_res_3:
                st.metric("风险等级", result.risk_level)

            st.progress(max(0.0, min(1.0, float(result.confidence))))
            st.text_area(
                "分析报告",
                value=result.analysis_report,
                height=240,
                disabled=True,
            )
        except ImportError:
            st.error("未安装 tradingagents，请先安装依赖后重试。")
        except Exception as exc:
            st.error(f"分析失败：{exc}")

st.markdown("---")

# 图表区域
col1, col2 = st.columns(2)

with col1:
    st.subheader("持仓分布")
    if positions.empty:
        st.info("无持仓数据")
    else:
        fig_pie = px.pie(
            positions,
            values="market_value",
            names="symbol",
            title="按市值分布",
            hole=0.4,
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(fig_pie, use_container_width=True)

with col2:
    st.subheader("盈亏对比")
    if positions.empty:
        st.info("无持仓数据")
    else:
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
if positions.empty:
    st.info("无持仓数据")
else:
    sector_summary = positions.groupby("sector")["market_value"].sum().reset_index()
    fig_sector = px.bar(
        sector_summary, x="sector", y="market_value", title="按行业分布", color="sector"
    )
    st.plotly_chart(fig_sector, use_container_width=True)
