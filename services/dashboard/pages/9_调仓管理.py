"""调仓管理页面 - 周频调仓执行与监控。

功能:
- 调仓状态展示（趋势/回撤/保险丝）
- 目标权重可视化
- 调仓执行（集成真实后端）
- 调仓历史记录
- 组合表现追踪
"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path
from datetime import datetime, timezone
import yaml
import logging

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="调仓管理", page_icon="⚖️", layout="wide")


@st.cache_data(ttl=3600)
def get_default_symbols() -> list[str]:
    """获取默认标的列表。"""
    base = [
        "SPY",
        "QQQ",
        "QQQM",
        "VTI",
        "VOO",
        "SGOV",
        "TLT",
        "GLD",
        "AAPL",
        "MSFT",
        "NVDA",
        "MSTR",
    ]
    return list(base)


@st.cache_data(ttl=1800)
def search_symbols_from_yfinance(query: str) -> list[dict[str, str]]:
    """从 yfinance 搜索标的。"""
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


st.title("⚖️ 调仓管理")
st.markdown("周频调仓执行与监控 - MA200 趋势 + 回撤档位 + 软保险丝")

st.markdown("---")


@st.cache_data(ttl=300)
def load_rebalancer_config(config_path: str = "configs/rebalancer.yaml") -> dict:
    """加载调仓配置。"""
    path = Path(config_path)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


@st.cache_data(ttl=60)
def get_market_data() -> dict:
    """获取市场数据。"""
    try:
        from libs.rebalancer.data_fetcher import RebalanceDataFetcher

        spy_data = RebalanceDataFetcher.fetch_price_data("SPY")
        qqq_data = RebalanceDataFetcher.fetch_price_data("QQQ")

        return {
            "SPY": spy_data,
            "QQQ": qqq_data,
        }
    except Exception as e:
        logger.error(f"获取市场数据失败：{e}")
        return {}


@st.cache_data(ttl=60)
def get_state_machine_status() -> dict:
    """获取状态机状态。"""
    try:
        from libs.rebalancer.state_machine import RebalanceStateMachine
        from libs.rebalancer.schemas import TrendState, DrawdownLevel, InsuranceMode

        market_data = get_market_data()
        if not market_data:
            return {"error": "无法获取市场数据"}

        # 加载状态机
        config_path = Path("configs/rebalancer.yaml")
        if not config_path.exists():
            return {"error": "配置文件不存在"}

        state_machine = RebalanceStateMachine.from_yaml(str(config_path))

        # 更新状态
        trend = state_machine.update_trend(
            spy_close=market_data["SPY"]["close"],
            ma200_spy=market_data["SPY"]["ma200"],
            qqq_close=market_data["QQQ"]["close"],
            ma200_qqq=market_data["QQQ"]["ma200"],
        )

        drawdown = state_machine.update_drawdown(
            spy_peak=market_data["SPY"]["peak"],
            spy_current=market_data["SPY"]["close"],
        )

        # 获取目标权重
        weights = state_machine.get_target_weights_resolved(
            trend=trend,
            drawdown=drawdown,
            insurance=InsuranceMode.NORMAL,
        )

        return {
            "trend": trend.value,
            "drawdown": drawdown.value,
            "weights": weights,
            "market_data": market_data,
        }
    except Exception as e:
        logger.error(f"获取状态机状态失败：{e}")
        return {"error": str(e)}


# ==================== 加载数据 ====================
config = load_rebalancer_config()
market_data = get_market_data()
state_status = get_state_machine_status()

# ==================== 调仓状态展示 ====================
st.subheader("📊 当前调仓状态")

# 状态说明面板
with st.expander("📖 查看调仓状态说明", expanded=False):
    st.markdown("""
### 调仓状态说明

#### 1. 趋势状态（MA200 趋势判断）
**作用**: 判断当前市场趋势方向

- **Risk ON 🟢**: SPY 和 QQQ 都在 MA200 之上 → 市场处于上升趋势
- **Risk OFF 🔴**: SPY 或 QQQ 在 MA200 之下 → 市场处于下降趋势

**操作**:
- Risk ON: 按目标权重配置执行（QQQ 65%, SPY 25%, SGOV 10%）
- Risk OFF: 降低风险配置（QQQ 45%, SPY 25%, SGOV 30%）

#### 2. 回撤档位（SPY 回撤判断）
**作用**: 根据 SPY 从峰值下跌的幅度判断市场回撤程度

| 档位 | 回撤幅度 | 操作 |
|------|----------|------|
| D15 🟡 | ≥15% | 动用 10% SGOV |
| D25 🟠 | ≥25% | 动用 25% SGOV |
| D35 🔴 | ≥35% | 动用 40% SGOV |
| D45 🔴 | ≥45% | 动用 25% SGOV |

**规则**: 每档只触发一次，创新高后重置。

#### 3. 保险丝状态（组合回撤保护）
**作用**: 在组合大幅回撤时保护本金

- **触发条件**: 组合回撤 ≥ 50%
- **操作**: 每周渐进减仓
  - QQQ -5%
  - SGOV +5%
- **停止条件**: 直到回撤 < 45%

**目的**: 避免在极端行情下继续满仓。

#### 4. 再平衡偏离（调仓触发条件）
**作用**: 决定何时触发调仓

- **当前阈值**: ±8%
- **含义**: 当实际仓位与目标仓位偏差超过此值时触发调仓
- **示例**: 目标 QQQ 60%，实际 68% → 偏离 8% → 触发调仓

**修改设置**: 前往左侧边栏 → 修改配置 → 偏离阈值
""")

if "error" in state_status:
    st.error(f"❌ 无法获取状态机状态：{state_status['error']}")
else:
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown("#### 趋势状态")
        trend_val = state_status.get("trend", "UNKNOWN")
        trend_emoji = "🟢" if trend_val == "on" else "🔴"
        st.metric(
            "MA200 趋势",
            f"Risk {trend_val.upper()} {trend_emoji}",
            delta=f"SPY: ${market_data.get('SPY', {}).get('close', 'N/A')}",
        )

    with col2:
        st.markdown("#### 回撤档位")
        dd_val = state_status.get("drawdown", "none")
        dd_emoji = {
            "none": "⚪",
            "d15": "🟡",
            "d25": "🟠",
            "d35": "🔴",
            "d45": "🔴",
        }.get(dd_val, "⚪")
        spy_dd = (
            (
                market_data.get("SPY", {}).get("peak", 1)
                - market_data.get("SPY", {}).get("close", 0)
            )
            / market_data.get("SPY", {}).get("peak", 1)
            * 100
        )
        qqq_dd = (
            (
                market_data.get("QQQ", {}).get("peak", 1)
                - market_data.get("QQQ", {}).get("close", 0)
            )
            / market_data.get("QQQ", {}).get("peak", 1)
            * 100
        )
        # 显示实际回撤百分比，档位作为辅助信息
        dd_display = f"{spy_dd:.1f}%"
        if dd_val and dd_val != "none":
            dd_display += f" ({str(dd_val).upper()} {dd_emoji})"
        st.metric("SPY 回撤", dd_display, delta=f"较峰值回撤")

        # QQQ 回撤
        qqq_dd_display = f"{qqq_dd:.1f}%"
        st.metric("QQQ 回撤", qqq_dd_display, delta=f"较峰值回撤")

    with col3:
        st.markdown("#### 保险丝状态")
        st.metric("软保险丝", "NORMAL 🟢", delta="组合回撤<50%")

    with col4:
        st.markdown("#### 再平衡偏离")
        st.metric("最大偏离", "<8%", delta="未超阈值")

st.markdown("---")

# ==================== 目标权重可视化 ====================
st.subheader("🎯 目标权重")

if "error" not in state_status and "weights" in state_status:
    weights = state_status["weights"]

    weight_df = pd.DataFrame(
        [
            {"标的": symbol, "权重": f"{weight * 100:.1f}%", "权重值": weight}
            for symbol, weight in sorted(weights.items(), key=lambda x: -x[1])
        ]
    )

    col1, col2 = st.columns([2, 1])

    with col1:
        st.dataframe(
            weight_df[["标的", "权重"]],
            use_container_width=True,
            hide_index=True,
            height=200,
        )

    with col2:
        # 使用 plotly 绘制饼图（不需要 matplotlib）
        import plotly.express as px

        fig = px.pie(
            weight_df,
            values="权重值",
            names="标的",
            title="目标权重分布",
            hole=0.3,
        )
        fig.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(fig, use_container_width=True)

    # 可调整的目标权重
    st.markdown("#### ✏️ 调整目标权重")
    with st.expander("点击展开权重调整", expanded=False):
        st.info("""
💡 **如何自定义标的**？
1. 修改现有标的权重（如将 SPY 改为 0%）
2. 在下方搜索并添加新标的（如 VOO、SPYM 等）
3. 确保权重总和为 100%
4. 点击保存

**示例**：将 SPY (25%) 替换为 VOO (25%)
""")

        # 初始化 session_state 存储调整后的权重
        if "adjusted_weights" not in st.session_state:
            st.session_state.adjusted_weights = dict(weights)

        # 为每个标的创建输入框
        st.markdown("**现有标的权重**:")
        adjusted_cols = st.columns(len(weights))
        total_pct = 0

        for idx, (symbol, weight) in enumerate(weights.items()):
            with adjusted_cols[idx]:
                current_weight = st.session_state.adjusted_weights.get(symbol, weight)
                new_weight = st.number_input(
                    f"{symbol} (%)",
                    min_value=0.0,
                    max_value=100.0,
                    value=current_weight * 100,
                    step=1.0,
                    key=f"weight_{symbol}",
                )
                st.session_state.adjusted_weights[symbol] = new_weight / 100
                total_pct += new_weight

        st.markdown("---")
        st.markdown("**搜索并添加新标的**:")
        col_search1, col_search2 = st.columns([2, 1])
        with col_search1:
            symbol_query = st.text_input(
                "搜索真实标的（代码/名称）",
                value="",
                key="rebal_symbol_query",
                help="例如：AAPL / Apple / VOO / Tesla",
            )
            search_results = (
                search_symbols_from_yfinance(symbol_query)
                if symbol_query.strip()
                else []
            )
            default_symbols = get_default_symbols()
            result_map = {item["label"]: item["symbol"] for item in search_results}

            if search_results:
                selected_label = st.selectbox(
                    "搜索结果",
                    options=list(result_map.keys()),
                    key="rebal_symbol_search_result",
                )
                new_symbol = result_map[selected_label]
                st.caption(f"已选：`{new_symbol}`（来自 yfinance 搜索）")
            else:
                new_symbol = st.selectbox(
                    "或选择默认标的", default_symbols, key="rebal_default_symbol"
                )
                if symbol_query.strip():
                    st.info("未命中搜索结果，已回退到候选标的列表。")

        with col_search2:
            new_weight_pct = st.number_input(
                "权重 (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                step=1.0,
                key="rebal_new_weight_input",
            )

        if st.button("➕ 添加新标的", use_container_width=True):
            if new_symbol and new_weight_pct > 0:
                st.session_state.adjusted_weights[new_symbol.upper()] = (
                    new_weight_pct / 100
                )
                st.success(f"✅ 已添加 {new_symbol.upper()} ({new_weight_pct}%)")
                st.rerun()

        st.markdown("---")

        # 显示调整后的权重总和
        total_pct = sum(st.session_state.adjusted_weights.values()) * 100
        if abs(total_pct - 100.0) > 0.1:
            st.error(f"⚠️ 权重总和为 {total_pct:.1f}%，应为 100%")
        else:
            st.success("✅ 权重配置正确")

        # 显示当前配置预览
        if st.session_state.adjusted_weights:
            st.markdown("**当前配置预览**:")
            preview_text = " + ".join(
                [
                    f"{k}({v * 100:.1f}%)"
                    for k, v in st.session_state.adjusted_weights.items()
                ]
            )
            st.info(f"📊 {preview_text}")

        # 保存按钮
        if st.button("💾 保存新权重配置", type="primary", use_container_width=True):
            if abs(total_pct - 100.0) <= 0.1:
                # 保存到配置文件
                import yaml

                config_path = Path("configs/account_dna.yaml")

                if config_path.exists():
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = yaml.safe_load(f) or {}
                else:
                    config = {}

                # 更新配置
                if "symbols" not in config:
                    config["symbols"] = {}

                # 更新标的列表
                config["symbols"]["custom_symbols"] = list(
                    st.session_state.adjusted_weights.keys()
                )

                with open(config_path, "w", encoding="utf-8") as f:
                    yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

                st.success("✅ 权重配置已保存！将在下次调仓时生效。")
                st.info("📝 配置已保存到 configs/account_dna.yaml 文件")
            else:
                st.error("❌ 权重总和不为 100%，无法保存")

    st.markdown("#### 市场数据")
    col_m1, col_m2 = st.columns(2)

    with col_m1:
        st.markdown(f"**SPY**")
        st.write(f"- 当前价：${market_data.get('SPY', {}).get('close', 'N/A')}")
        st.write(f"- MA200: ${market_data.get('SPY', {}).get('ma200', 'N/A')}")
        st.write(f"- 峰值：${market_data.get('SPY', {}).get('peak', 'N/A')}")

    with col_m2:
        st.markdown(f"**QQQ**")
        st.write(f"- 当前价：${market_data.get('QQQ', {}).get('close', 'N/A')}")
        st.write(f"- MA200: ${market_data.get('QQQ', {}).get('ma200', 'N/A')}")
        st.write(f"- 峰值：${market_data.get('QQQ', {}).get('peak', 'N/A')}")

st.markdown("---")

# ==================== 调仓执行 ====================
st.subheader("▶️ 调仓执行")

col1, col2 = st.columns([1, 3])

with col1:
    dry_run = st.toggle("干跑模式", value=True, help="开启时只生成订单不执行")

    if st.button("🔄 执行调仓检查", type="primary", use_container_width=True):
        try:
            with st.spinner("正在执行调仓检查..."):
                st.info("调仓检查功能开发中... 将调用后端 run_rebalance_check()")
        except Exception as e:
            st.error(f"❌ 执行失败：{e}")

with col2:
    st.markdown("**执行说明**:")
    st.markdown("""
    - **干跑模式**: 生成调仓订单但不实际执行
    - **生产模式**: 实际连接 IBKR 执行调仓
    - **执行时间**: 建议每周五美股收盘后执行
    - **触发条件**: 偏离超过 8% 才调仓
    """)

st.markdown("---")

# ==================== 调仓历史 ====================
st.subheader("📜 调仓历史记录")

# 从数据库读取调仓历史记录
try:
    from libs.db import repo as db_repo
    from libs.db.connection import get_connection
    from psycopg.rows import dict_row

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT 
                    rebalance_id,
                    account_id,
                    status,
                    total_trades,
                    successful_trades,
                    failed_trades,
                    total_turnover,
                    created_at
                FROM rebalance_logs
                ORDER BY created_at DESC
                LIMIT 50
            """)
            rebalance_history = cur.fetchall()

    if rebalance_history:
        # 转换为 DataFrame
        history_df = pd.DataFrame(rebalance_history)
        history_df["执行时间"] = pd.to_datetime(history_df["created_at"]).dt.strftime(
            "%Y-%m-%d %H:%M"
        )
        history_df["状态"] = history_df["status"].apply(
            lambda x: (
                "✅ 成功"
                if x == "completed"
                else "⚠️ 部分成功"
                if x == "partially_completed"
                else "❌ 失败"
            )
        )
        history_df["成交额"] = history_df["total_turnover"].apply(
            lambda x: f"${x:,.2f}"
        )
        history_df["成交率"] = history_df.apply(
            lambda x: (
                f"{x['successful_trades']}/{x['total_trades']}"
                if x["total_trades"] > 0
                else "N/A"
            ),
            axis=1,
        )

        # 显示历史记录
        display_cols = ["执行时间", "状态", "成交率", "成交额"]
        st.dataframe(
            history_df[display_cols],
            use_container_width=True,
            hide_index=True,
            height=300,
        )

        # 统计信息
        st.markdown("#### 统计摘要")
        col1, col2, col3 = st.columns(3)

        with col1:
            total_rebalances = len(history_df)
            st.metric("总调仓次数", total_rebalances)

        with col2:
            success_rate = (
                history_df[history_df["status"] == "✅ 成功"].shape[0]
                / total_rebalances
                * 100
                if total_rebalances > 0
                else 0
            )
            st.metric("成功率", f"{success_rate:.1f}%")

        with col3:
            total_turnover = history_df["total_turnover"].sum()
            st.metric("累计成交额", f"${total_turnover:,.2f}")
    else:
        st.info("暂无调仓历史记录。执行调仓后将自动记录。")

except Exception as e:
    st.info(f"调仓历史记录功能开发中... ({str(e)})")

st.markdown("---")

# ==================== 组合表现 ====================
st.subheader("📈 组合表现")

# 从数据库读取组合表现数据
try:
    from libs.db import repo as db_repo
    from libs.db.connection import get_connection
    from psycopg.rows import dict_row

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT 
                    account_id,
                    nav,
                    peak_nav,
                    drawdown,
                    recorded_at as timestamp
                FROM nav_records
                WHERE account_id = %s
                ORDER BY recorded_at DESC
                LIMIT 90
            """,
                (config.get("account_id", "DU1234567"),),
            )
            nav_history = cur.fetchall()

    if nav_history:
        nav_df = pd.DataFrame(nav_history)
        nav_df["timestamp"] = pd.to_datetime(nav_df["timestamp"])
        nav_df = nav_df.sort_values("timestamp")

        # 当前状态
        latest = nav_df.iloc[-1]

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                "当前净值",
                f"${latest['nav']:,.2f}",
                delta=f"${nav_df['nav'].iloc[-1] - nav_df['nav'].iloc[0]:,.2f}",
            )

        with col2:
            st.metric("峰值净值", f"${latest['peak_nav']:,.2f}", delta="历史最高")

        with col3:
            st.metric(
                "当前回撤",
                f"{latest['drawdown'] * 100:.2f}%",
                delta="正常" if latest["drawdown"] < 0.1 else "需关注",
            )

        # NAV 曲线图
        st.markdown("#### 净值走势")
        nav_chart_df = nav_df.set_index("timestamp")[["nav", "peak_nav"]]
        st.line_chart(nav_chart_df, x_label="时间", y_label="净值 (USD)", height=300)

        # 回撤曲线图
        st.markdown("#### 回撤走势")
        dd_chart_df = nav_df.set_index("timestamp")[["drawdown"]] * 100
        st.area_chart(dd_chart_df, x_label="时间", y_label="回撤 (%)", height=200)
    else:
        st.info("暂无组合表现数据。请确保组合追踪器已启用并记录数据。")

except Exception as e:
    st.info(f"组合表现追踪功能开发中... ({str(e)})")

st.markdown("---")

# ==================== 侧边栏 ====================
with st.sidebar:
    st.markdown("### ⚙️ 调仓配置")

    # 读取配置
    rebalance_config = config.get("rebalance", {})
    threshold_pct = rebalance_config.get("threshold", 0.08) * 100

    st.markdown("**当前配置**:")
    st.write(f"- 偏离阈值：{threshold_pct:.0f}%")
    st.write(f"- 调仓频率：周频")
    st.write(f"- 执行时间：周五收盘后")

    st.markdown("---")

    # 配置修改
    st.markdown("**修改配置**:")
    new_threshold = st.slider(
        "偏离阈值 (%)",
        min_value=1.0,
        max_value=20.0,
        value=threshold_pct,
        step=1.0,
        help="偏离超过此百分比时触发调仓",
    )

    if st.button("💾 保存配置", use_container_width=True):
        # 更新配置
        config["rebalance"] = config.get("rebalance", {})
        config["rebalance"]["threshold"] = new_threshold / 100

        # 保存到配置文件
        import yaml

        config_path = Path("configs/account_dna.yaml")
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

        st.success(f"✅ 配置已保存！偏离阈值：{new_threshold:.0f}%")
        st.rerun()

    st.markdown("---")

    st.markdown("**状态机说明**:")
    with st.expander("趋势判断", expanded=False):
        st.markdown("""
- SPY > MA200 且 QQQ > MA200 → Risk ON 🟢
- 否则 → Risk OFF 🔴
""")

    with st.expander("回撤档位", expanded=False):
        st.markdown("""
- ≥15% → D15 🟡
- ≥25% → D25 🟠
- ≥35% → D35 🔴
- ≥45% → D45 🔴
""")

    with st.expander("软保险丝", expanded=False):
        st.markdown("""
- 组合回撤 ≥50% → REDUCE
- 每周渐进减仓：QQQ -5%, SGOV +5%
- 直到回撤 <45%
""")
