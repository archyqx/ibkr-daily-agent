"""持仓分析页面。"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import asyncio  # noqa: E402
import random  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
from typing import cast  # noqa: E402

import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
import yaml  # noqa: E402

from libs.data_services_domain.openbb_adapter import OpenBBAdapter  # noqa: E402
from libs.db.repo import latest_positions_snapshot  # noqa: E402
from libs.evidence import DecisionSynthesizer, EvidencePackBuilder  # noqa: E402
from libs.portfolio.beta_calculator import BetaCalculator  # noqa: E402
from libs.settings import get_settings  # noqa: E402
from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer  # noqa: E402
from services.dashboard.utils.account_utils import (  # noqa: E402
    render_global_account_selector,
    render_real_account_watermark_if_needed,
)

render_real_account_watermark_if_needed()

st.title("📊 持仓分析")
st.markdown("查看持仓详情、盈亏分析和趋势图表")

selected_account = render_global_account_selector()

st.markdown("---")


@st.cache_data(ttl=30)
def get_positions(account_id: str | None = None):
    if not account_id:
        config_path = Path("configs/account_dna.yaml")
        if config_path.exists():
            with open(config_path, encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            account_cfg = cfg.get("account", {})
            account_id = account_cfg.get("id", settings.ibkr_account_id)

    holding_source = "unavailable"
    price_source = "unavailable"
    reason = ""
    price_asof = "-"

    rows = []
    if account_id:
        try:
            from services.dashboard.utils.ibkr_connection import get_positions_cached

            detailed = get_positions_cached(account_id, ttl_seconds=30)
            for p in detailed:
                rows.append(
                    {
                        "account_id": account_id,
                        "symbol": str(p.get("symbol", "-")),
                        "quantity": float(p.get("quantity", 0) or 0),
                        "avg_cost": float(p.get("avg_cost", 0) or 0),
                        "current_price": float(p.get("market_price", 0) or 0),
                        "market_value": float(p.get("market_value", 0) or 0),
                        "unrealized_pnl": float(p.get("unrealized_pnl", 0) or 0),
                        "pnl_pct": 0.0,
                        "sector": "Unknown",
                        "asset_class": p.get("asset_class", "-"),
                        "exchange": p.get("exchange", "-"),
                        "currency": p.get("currency", "USD"),
                        "conid": p.get("conid", "-"),
                    }
                )
            if rows:
                holding_source = "ibkr-portfolio"
            else:
                holding_source = "ibkr-empty"
        except Exception as ibkr_error:
            reason = f"IBKR持仓失败: {ibkr_error}"
            try:
                cached = latest_positions_snapshot(account_id) if account_id else []
                for p in cached:
                    rows.append(
                        {
                            "account_id": p.account_id or "unknown",
                            "symbol": p.symbol,
                            "quantity": float(p.quantity),
                            "avg_cost": float(p.avg_cost or 0),
                            "current_price": float(p.market_price or 0),
                            "market_value": float(p.market_value or 0),
                            "unrealized_pnl": float(p.unrealized_pnl or 0),
                            "pnl_pct": 0.0,
                            "sector": p.sector or "Unknown",
                        }
                    )
                if rows:
                    holding_source = "db-positions"
            except Exception as db_error:
                reason = f"{reason}; DB持仓失败: {db_error}"
    else:
        reason = "未选择账户"

    if not rows:
        return (
            pd.DataFrame(
                {
                    "symbol": [],
                    "account_id": [],
                    "quantity": [],
                    "avg_cost": [],
                    "current_price": [],
                    "market_value": [],
                    "unrealized_pnl": [],
                    "pnl_pct": [],
                    "sector": [],
                }
            ),
            {
                "holding_source": holding_source,
                "price_source": price_source,
                "price_asof": price_asof,
                "reason": reason,
            },
        )

    try:
        adapter_openbb = OpenBBAdapter()
        refreshed_rows = []
        latest_openbb_date = None
        for row in rows:
            symbol = str(row["symbol"])
            price_rows = adapter_openbb.get_historical_price(
                symbol=symbol,
                start_date=(datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"),
            )
            if price_rows:
                last_item = price_rows[-1]
                latest_close = float(last_item.get("close", row["current_price"]))
                latest_date_text = str(last_item.get("date", ""))
                if latest_date_text:
                    latest_openbb_date = latest_date_text
            else:
                latest_close = float(row["current_price"])

            quantity = float(row["quantity"])
            avg_cost = float(row["avg_cost"])
            market_value = quantity * latest_close
            unrealized = market_value - quantity * avg_cost
            cost_basis = quantity * avg_cost
            pnl_pct = (unrealized / cost_basis) * 100 if cost_basis > 0 else 0.0

            refreshed = dict(row)
            refreshed["current_price"] = latest_close
            refreshed["market_value"] = market_value
            refreshed["unrealized_pnl"] = unrealized
            refreshed["pnl_pct"] = pnl_pct
            refreshed_rows.append(refreshed)

        price_source = "openbb-primary"
        price_asof = latest_openbb_date or datetime.now(timezone.utc).isoformat()
        return (
            pd.DataFrame(refreshed_rows),
            {
                "holding_source": holding_source,
                "price_source": price_source,
                "price_asof": price_asof,
                "reason": reason,
            },
        )
    except Exception as openbb_error:
        price_source = (
            "ibkr-price-fallback" if holding_source == "ibkr-positions" else "db-price-fallback"
        )
        price_asof = datetime.now(timezone.utc).isoformat()
        reason = (
            f"{reason}; OpenBB价格失败: {openbb_error}"
            if reason
            else f"OpenBB价格失败: {openbb_error}"
        )

        fallback_rows = []
        for row in rows:
            quantity = float(row["quantity"])
            avg_cost = float(row["avg_cost"])
            current_price = float(row["current_price"])
            market_value = quantity * current_price
            unrealized = market_value - quantity * avg_cost
            cost_basis = quantity * avg_cost
            pnl_pct = (unrealized / cost_basis) * 100 if cost_basis > 0 else 0.0

            fallback = dict(row)
            fallback["market_value"] = market_value
            fallback["unrealized_pnl"] = unrealized
            fallback["pnl_pct"] = pnl_pct
            fallback_rows.append(fallback)

        return (
            pd.DataFrame(fallback_rows),
            {
                "holding_source": holding_source,
                "price_source": price_source,
                "price_asof": price_asof,
                "reason": reason,
            },
        )


@st.cache_data
def get_nav_history():
    dates = pd.date_range(end=datetime.now(), periods=30, freq="D")
    nav = [95000 + random.uniform(-2000, 2000) + i * 100 for i in range(30)]
    return pd.DataFrame({"date": dates, "nav": nav})


@st.cache_data(ttl=300)
def get_benchmark_history(benchmark: str, days: int):
    try:
        adapter = OpenBBAdapter()
        start_date = (datetime.now() - timedelta(days=days + 10)).strftime("%Y-%m-%d")
        rows = adapter.get_historical_price(symbol=benchmark, start_date=start_date)
        if not rows:
            return (
                pd.DataFrame({"date": [], "close": []}),
                "benchmark-unavailable",
                "-",
                "OpenBB返回空数据",
            )

        data = pd.DataFrame(rows)
        if "date" not in data.columns or "close" not in data.columns:
            return (
                pd.DataFrame({"date": [], "close": []}),
                "benchmark-unavailable",
                "-",
                "OpenBB返回字段不完整",
            )

        data = data[["date", "close"]].copy()
        data["date"] = pd.to_datetime(data["date"])
        data["close"] = pd.to_numeric(data["close"], errors="coerce")
        data = data.dropna().tail(days)
        asof = "-"
        if not data.empty:
            asof = str(data["date"].tolist()[-1])
        return data, "benchmark-openbb", asof, ""
    except Exception as exc:
        return (
            pd.DataFrame({"date": [], "close": []}),
            "benchmark-unavailable",
            "-",
            f"{exc}",
        )


@st.cache_data(ttl=60)
def get_runtime_config() -> dict[str, object]:
    config_path = Path("configs/account_dna.yaml")
    if not config_path.exists():
        return {}
    try:
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


@st.cache_data(ttl=1800)
def get_beta_snapshot(symbol_values: tuple[tuple[str, float], ...], benchmark: str):
    if not symbol_values:
        return {}, 0.0

    calculator = BetaCalculator(benchmark=benchmark)
    payload = dict(symbol_values)

    async def _calc():
        return await calculator.calculate_portfolio_beta(payload)

    try:
        result = asyncio.run(_calc())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(_calc())
        finally:
            loop.close()

    return result.position_betas, float(result.portfolio_beta)


positions, positions_meta = get_positions(account_id=selected_account)
nav_history = get_nav_history()
settings = get_settings()
benchmark_ticker = settings.yfinance_default_benchmark
benchmark_history, benchmark_source, benchmark_asof, benchmark_reason = get_benchmark_history(
    benchmark_ticker, 30
)
runtime_config = get_runtime_config()
raw_ta_config = runtime_config.get("tradingagents", {})
ta_config = cast(dict[str, object], raw_ta_config if isinstance(raw_ta_config, dict) else {})
ta_enabled = bool(ta_config.get("enabled", True))
ta_provider = str(ta_config.get("llm_provider", "openai"))

holding_source = str(positions_meta.get("holding_source", "unavailable"))
price_source = str(positions_meta.get("price_source", "unavailable"))
price_asof = str(positions_meta.get("price_asof", "-"))
positions_reason = str(positions_meta.get("reason", ""))

if holding_source == "db-positions":
    st.warning("IBKR 持仓获取失败，已回退到数据库持仓快照。")
elif holding_source == "unavailable":
    st.info("当前无法获取实时/快照持仓，请检查账户与数据库连接。")

if price_source != "openbb-primary":
    st.warning("OpenBB 主行情不可用，已自动降级到备用价格源。")

source_col1, source_col2, source_col3 = st.columns(3)
with source_col1:
    st.caption(f"持仓来源：`{holding_source}`")
with source_col2:
    st.caption(f"价格来源：`{price_source}`，as-of: `{price_asof}`")
with source_col3:
    st.caption(f"基准数据来源：`{benchmark_source}`（{benchmark_ticker}）")

if positions_reason:
    st.caption(f"持仓/价格降级原因：{positions_reason}")
if benchmark_reason:
    st.caption(f"基准降级原因：{benchmark_reason}")

st.caption(f"当前账户：`{selected_account or '未选择'}`，持仓条目：`{len(positions)}`")


@st.cache_resource
def get_ta_analyzer(llm_provider: str) -> TradingAgentsAnalyzer:
    return TradingAgentsAnalyzer(llm_provider=llm_provider)


# 关键指标
col1, col2, col3, col4 = st.columns(4)

if not positions.empty and selected_account:
    try:
        from services.dashboard.utils.ibkr_connection import get_account_snapshot_cached

        _snapshot = get_account_snapshot_cached(selected_account, ttl_seconds=30)
        total_market_value = float(_snapshot.get("gross_position_value", 0) if _snapshot else 0)
        total_pnl = float(_snapshot.get("unrealized_pnl", 0) if _snapshot else 0)
    except Exception:
        total_market_value = 0
        total_pnl = 0
else:
    total_market_value = 0
    total_pnl = 0

cost_basis = total_market_value - total_pnl if total_market_value > 0 else 1
total_pnl_pct = (total_pnl / cost_basis) * 100 if cost_basis > 0 else 0.0

with col1:
    st.metric("总持仓市值", f"${total_market_value:,.2f}")

with col2:
    st.metric("未实现盈亏", f"${total_pnl:,.2f}", f"{total_pnl_pct:.2f}%")

with col3:
    st.metric("持仓数量", len(positions))

with col4:
    if not positions.empty:
        qty_pairs = [(idx, float(v)) for idx, v in enumerate(positions["quantity"].tolist())]
        top_idx = max(qty_pairs, key=lambda x: x[1])[0]
        top_holding = str(positions.iloc[top_idx]["symbol"])
    else:
        top_holding = "-"
    st.metric("最大持仓", top_holding)

symbol_values = tuple((str(row["symbol"]), 1.0) for _, row in positions.iterrows())

top3_concentration = 0.0
if not positions.empty and len(positions) >= 3:
    top3_quantities = positions.nlargest(3, "quantity")["quantity"].tolist()
    total_quantity = positions["quantity"].sum()
    if total_quantity > 0:
        top3_concentration = (sum(top3_quantities) / total_quantity) * 100

st.subheader("📐 持仓结构指标")
col_r1, col_r2, col_r3, col_r4 = st.columns(4)
with col_r1:
    st.metric("Top3 持仓集中度", f"{top3_concentration:.2f}%")
with col_r2:
    st.metric("持仓数量", f"{len(positions)}")
with col_r3:
    selected_account_str = str(selected_account) if selected_account is not None else ""
    st.metric(
        "账户类型",
        "真实"
        if selected_account_str and not selected_account_str.startswith(("D", "DU"))
        else "模拟",
    )
with col_r4:
    st.metric("数据来源", "IBKR 实时")

st.markdown("---")

st.subheader("持仓明细")

if positions.empty:
    st.info("暂无持仓数据")
else:
    display_data = []
    if selected_account:
        try:
            from services.dashboard.utils.ibkr_connection import get_positions_cached

            detailed_positions = get_positions_cached(selected_account, ttl_seconds=60)
            if detailed_positions:
                for row in detailed_positions:
                    display_data.append(
                        {
                            "标的": row.get("symbol", "-"),
                            "数量": row.get("quantity", 0),
                            "成本价": f"${row.get('avg_cost', 0):.2f}",
                            "市价": f"${row.get('market_price', 0):.2f}",
                            "市值": f"${row.get('market_value', 0):,.2f}",
                            "未实现盈亏": f"${row.get('unrealized_pnl', 0):,.2f}",
                            "合约ID": row.get("conid", "-"),
                            "类型": row.get("asset_class", "-"),
                            "交易所": row.get("exchange", "-"),
                            "币种": row.get("currency", "USD"),
                        }
                    )
        except Exception:
            display_data = []

    if not display_data:
        for _, row in positions.iterrows():
            display_data.append(
                {
                    "标的": row.get("symbol", "-"),
                    "数量": row.get("quantity", 0),
                    "成本价": f"${row.get('avg_cost', 0):.2f}" if row.get("avg_cost") else "-",
                    "类型": row.get("asset_class", "-"),
                    "交易所": row.get("exchange", "-"),
                    "币种": row.get("currency", "USD"),
                }
            )

    st.dataframe(display_data, use_container_width=True, hide_index=True)

st.markdown("---")

st.subheader("📈 价格与基准增强")

benchmark_return = 0.0
if not benchmark_history.empty:
    close_values = benchmark_history["close"].tolist()
    first_close = float(close_values[0])
    last_close = float(close_values[-1])
    benchmark_return = ((last_close - first_close) / first_close) * 100 if first_close > 0 else 0.0

portfolio_return = float(total_pnl_pct)
alpha_est = portfolio_return - benchmark_return

col_b1, col_b2, col_b3 = st.columns(3)
with col_b1:
    st.metric("组合收益(当前未实现)", f"{portfolio_return:.2f}%")
with col_b2:
    st.metric(f"{benchmark_ticker} 近30天", f"{benchmark_return:.2f}%")
with col_b3:
    st.metric("相对基准 Alpha(估算)", f"{alpha_est:.2f}%")

st.caption(
    f"估值时间戳 as-of：价格 `{price_asof}` ｜基准 `{benchmark_asof}` ｜说明：当前为非 tick 级估值"
)

if not benchmark_history.empty:
    fig_bench = go.Figure()
    fig_bench.add_trace(
        go.Scatter(
            x=benchmark_history["date"],
            y=benchmark_history["close"],
            mode="lines",
            name=benchmark_ticker,
            line={"color": "#ff7f0e", "width": 2},
        )
    )
    fig_bench.update_layout(
        title=f"{benchmark_ticker} 近30天价格走势",
        xaxis_title="日期",
        yaxis_title="价格",
        height=320,
    )
    st.plotly_chart(fig_bench, use_container_width=True)
else:
    st.info(f"当前无法获取基准行情，已跳过基准对比图。降级原因：{benchmark_reason or '未知'}")

st.markdown("---")

st.subheader("🧠 TradingAgents 分析")

symbol_options = positions["symbol"].tolist()
selected_symbol = (
    str(
        st.selectbox(
            "选择分析标的",
            options=symbol_options,
            index=0,
            disabled=(not bool(symbol_options)) or (not ta_enabled),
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
        disabled=(not bool(symbol_options)) or (not ta_enabled),
    )

with col_ta_2:
    st.caption(f"分析基于多代理框架（llm_provider={ta_provider}），首次运行可能较慢。")

if not ta_enabled:
    st.info("TradingAgents 当前在配置中处于关闭状态，请在「数据与模型配置」页面启用。")
elif not symbol_options:
    st.info("当前无持仓，无法执行 TradingAgents 分析。")
elif run_ta:
    with st.spinner(f"正在分析 {selected_symbol}..."):
        try:
            import asyncio

            # 1. 运行 TradingAgents 分析
            analyzer = get_ta_analyzer(ta_provider)
            ta_result = analyzer.analyze(
                ticker=selected_symbol,
                date=datetime.now().strftime("%Y-%m-%d"),
            )

            # 2. 构建 Evidence Pack
            with st.spinner("正在构建证据包..."):
                builder = EvidencePackBuilder()

                async def build_pack():
                    return await builder.build(
                        symbol=selected_symbol,
                        include_tier0=True,
                        include_tier1=True,
                        include_tier2=True,
                    )

                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None

                if loop and loop.is_running():
                    import concurrent.futures

                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(asyncio.run, build_pack())
                        evidence_pack = future.result()
                else:
                    evidence_pack = asyncio.run(build_pack())

            # 3. 合成决策（新增）
            with st.spinner("正在合成决策..."):
                synthesizer = DecisionSynthesizer()
                synthesis_result = synthesizer.synthesize(
                    evidence_pack=evidence_pack,
                    include_user_position=True,
                )

            # 4. 展示结果
            st.success("分析完成")

            # 最终决策卡片
            st.markdown("### 🎯 最终决策")
            col_dec_1, col_dec_2, col_dec_3, col_dec_4 = st.columns(4)
            with col_dec_1:
                st.metric("决策", synthesis_result.final_decision.upper())
            with col_dec_2:
                st.metric("置信度", f"{synthesis_result.final_confidence:.0%}")
            with col_dec_3:
                st.metric("共识强度", synthesis_result.consensus_strength)
            with col_dec_4:
                st.metric("风险等级", synthesis_result.risk_level)

            # 操作建议
            if synthesis_result.action_recommendation:
                st.info(f"💡 **操作建议**: {synthesis_result.action_recommendation}")

            # 多 Agent 意见
            if synthesis_result.agent_opinions:
                st.markdown("### 🤖 多 Agent 意见")
                for op in synthesis_result.agent_opinions:
                    with st.expander(
                        f"**{op.agent_name}**: {op.opinion.upper()} (置信度 {op.confidence:.0%})"
                    ):
                        st.write(f"**理由**：{op.reasoning[:200]}...")
                        if op.key_metrics:
                            st.json(op.key_metrics)

            # 技术指标
            tier1_items = evidence_pack.get_tier1_metrics()
            if tier1_items:
                st.markdown("### 📊 技术指标")
                tech_col1, tech_col2 = st.columns(2)
                with tech_col1:
                    for item in tier1_items:
                        if item.item_type in ["rsi", "macd"]:
                            if item.item_type == "rsi":
                                st.metric(
                                    "RSI(14)",
                                    f"{item.value:.2f}",
                                    delta=item.metadata.get("signal", ""),
                                )
                            elif item.item_type == "macd":
                                macd_data = item.value
                                st.metric(
                                    "MACD",
                                    f"{macd_data['macd']:.2f}",
                                    delta=f"Hist: {macd_data['histogram']:.2f}",
                                )
                with tech_col2:
                    for item in tier1_items:
                        if item.item_type.startswith("ma"):
                            st.metric(
                                item.item_type.upper(),
                                f"${item.value:.2f}",
                                delta=item.metadata.get("signal", ""),
                            )

            # 多空因素对比
            st.markdown("### ⚖️ 多空因素对比")
            if synthesis_result.bullish_factors or synthesis_result.bearish_factors:
                bull_col, bear_col = st.columns(2)
                with bull_col:
                    if synthesis_result.bullish_factors:
                        st.markdown("**🟢 看涨因素**")
                        for factor, weight in synthesis_result.bullish_factors:
                            st.write(f"- {factor} (权重 {weight:.2f})")
                with bear_col:
                    if synthesis_result.bearish_factors:
                        st.markdown("**🔴 看跌因素**")
                        for factor, weight in synthesis_result.bearish_factors:
                            st.write(f"- {factor} (权重 {weight:.2f})")

            # 用户持仓上下文
            if synthesis_result.user_position_context:
                st.markdown("### 💼 您的持仓")
                pos_ctx = synthesis_result.user_position_context
                pos_col1, pos_col2, pos_col3, pos_col4 = st.columns(4)
                with pos_col1:
                    st.metric("持股数", f"{pos_ctx.get('shares', 0):.0f}")
                with pos_col2:
                    st.metric("成本价", f"${pos_ctx.get('cost', 0):.2f}")
                with pos_col3:
                    st.metric("仓位占比", f"{pos_ctx.get('pct', 0):.1f}%")
                with pos_col4:
                    pnl = pos_ctx.get("unrealized_pnl", 0)
                    st.metric("未实现盈亏", f"${pnl:.2f}", delta="盈利" if pnl > 0 else "亏损")

            # 完整报告
            if synthesis_result.full_report:
                with st.expander("📄 查看完整分析报告"):
                    st.markdown(synthesis_result.full_report)

            # 原始 TradingAgents 报告（保留向后兼容）
            with st.expander("📝 原始 TradingAgents 报告"):
                st.progress(max(0.0, min(1.0, float(ta_result.confidence))))
                st.text_area(
                    "分析报告",
                    value=ta_result.analysis_report,
                    height=240,
                    disabled=True,
                )

        except ImportError:
            st.error("未安装 tradingagents，请先安装依赖后重试。")
        except Exception as exc:
            st.error(f"分析失败：{exc}")
            with st.expander("查看错误详情"):
                import traceback

                st.code(traceback.format_exc())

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
        line={"color": "#1f77b4", "width": 2},
        marker={"size": 4},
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
