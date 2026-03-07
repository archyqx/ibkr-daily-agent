"""交易审计页面 - 执行质量分析与合规审计。"""

# pyright: reportMissingImports=false

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, timezone
from pathlib import Path
import yaml

st.set_page_config(page_title="交易审计", page_icon="📊", layout="wide")

st.title("📊 交易审计")
st.markdown("分析交易执行质量、合规性和绩效归因")

st.markdown("---")

# ==================== 筛选区 ====================
st.subheader("🔍 筛选条件")

col1, col2, col3, col4 = st.columns(4)

with col1:
    start_date = st.date_input(
        "开始日期",
        value=datetime.now().date() - timedelta(days=30),
        key="audit_start_date",
    )

with col2:
    end_date = st.date_input(
        "结束日期", value=datetime.now().date(), key="audit_end_date"
    )

with col3:
    symbol_filter = st.multiselect(
        "标的筛选",
        ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "TSLA"],
        default=[],
        key="audit_symbol_filter",
    )

with col4:
    side_filter = st.selectbox(
        "交易方向", ["全部", "买入", "卖出"], index=0, key="audit_side_filter"
    )


# ==================== 模拟审计数据（TODO: 连接数据库） ====================
@st.cache_data
def get_audit_data(start_date, end_date):
    """获取审计数据（模拟数据，实际应从数据库读取）。"""
    # 模拟数据
    data = [
        {
            "audit_id": "a1b2c3d4",
            "timestamp": datetime.now(timezone.utc) - timedelta(days=1),
            "symbol": "AAPL",
            "side": "买入",
            "quantity": 100,
            "limit_price": 150.00,
            "filled_price": 149.50,
            "filled_amount": 14950.00,
            "slippage_pct": 0.33,
            "slippage_quality": "excellent",
            "compliance_passed": True,
            "overall_score": 95,
        },
        {
            "audit_id": "e5f6g7h8",
            "timestamp": datetime.now(timezone.utc) - timedelta(days=2),
            "symbol": "MSFT",
            "side": "买入",
            "quantity": 50,
            "limit_price": 300.00,
            "filled_price": 301.50,
            "filled_amount": 15075.00,
            "slippage_pct": -0.50,
            "slippage_quality": "poor",
            "compliance_passed": False,
            "overall_score": 60,
        },
        {
            "audit_id": "i9j0k1l2",
            "timestamp": datetime.now(timezone.utc) - timedelta(days=3),
            "symbol": "SPY",
            "side": "卖出",
            "quantity": 200,
            "limit_price": 400.00,
            "filled_price": 401.00,
            "filled_amount": 80200.00,
            "slippage_pct": 0.25,
            "slippage_quality": "good",
            "compliance_passed": True,
            "overall_score": 85,
        },
    ]

    df = pd.DataFrame(data)
    return df


# 应用筛选
audit_df = get_audit_data(start_date, end_date)

if symbol_filter:
    audit_df = audit_df[audit_df["symbol"].isin(symbol_filter)]

if side_filter != "全部":
    audit_df = audit_df[audit_df["side"] == side_filter]

# ==================== 关键指标 ====================
st.subheader("📈 关键指标")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    total_trades = len(audit_df)
    st.metric("总交易次数", total_trades)

with col2:
    avg_score = audit_df["overall_score"].mean() if total_trades > 0 else 0
    st.metric("平均审计评分", f"{avg_score:.1f}")

with col3:
    compliance_rate = (
        (audit_df["compliance_passed"].mean() * 100) if total_trades > 0 else 0
    )
    st.metric("合规率", f"{compliance_rate:.1f}%")

with col4:
    excellent_rate = (
        (audit_df["slippage_quality"] == "excellent").mean() * 100
        if total_trades > 0
        else 0
    )
    st.metric("优秀滑点率", f"{excellent_rate:.1f}%")

with col5:
    poor_rate = (
        (audit_df["slippage_quality"] == "poor").mean() * 100 if total_trades > 0 else 0
    )
    st.metric("差滑点率", f"{poor_rate:.1f}%")

st.markdown("---")

# ==================== 审计明细 ====================
st.subheader("📋 审计明细")

# 格式化显示（保留原始数值列用于样式）
display_df = audit_df.copy()
display_df["timestamp"] = display_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
display_df["slippage_pct"] = display_df["slippage_pct"].apply(lambda x: f"{x:.2f}%")
display_df["filled_amount"] = display_df["filled_amount"].apply(lambda x: f"${x:,.2f}")
display_df["overall_score_display"] = display_df["overall_score"].apply(
    lambda x: f"{x:.0f}"
)


# 使用样式（在格式化前应用）
def color_score(val):
    try:
        score = float(val)
        if score >= 90:
            return "color: green; font-weight: bold"
        elif score >= 75:
            return "color: orange; font-weight: bold"
        else:
            return "color: red; font-weight: bold"
    except (ValueError, TypeError):
        return ""


# 创建显示用的 DataFrame（格式化后）
display_df = audit_df.copy()
display_df = display_df.rename(
    columns={
        "timestamp": "时间",
        "symbol": "标的",
        "side": "方向",
        "quantity": "数量",
        "limit_price": "限价",
        "filled_price": "成交价",
        "filled_amount": "成交金额",
        "slippage_pct": "滑点",
        "slippage_quality": "滑点质量",
        "compliance_passed": "合规",
        "overall_score": "评分",
    }
)

# 应用样式（在重命名后）
styled_display = display_df.style.applymap(color_score, subset=["评分"])

# 显示数据
st.dataframe(styled_display, use_container_width=True, height=400)

st.markdown("---")

# ==================== 问题交易 ====================
if (audit_df["overall_score"] < 75).any():
    st.subheader("⚠️ 问题交易")

    problem_trades = audit_df[audit_df["overall_score"] < 75]

    for idx, row in problem_trades.iterrows():
        with st.expander(
            f"{row['symbol']} {row['side']} - 评分{row['overall_score']:.0f}"
        ):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"""
                **基本信息**
                - 时间：{row["timestamp"].strftime("%Y-%m-%d %H:%M")}
                - 标的：{row["symbol"]}
                - 方向：{row["side"]}
                - 数量：{row["quantity"]}股
                """)
            with col2:
                st.markdown(f"""
                **执行质量**
                - 限价：${row["limit_price"]:.2f}
                - 成交价：${row["filled_price"]:.2f}
                - 滑点：{row["slippage_pct"]:.2f}%
                - 质量：{row["slippage_quality"]}
                """)

            st.warning(f"⚠️ 评分低于 75，需要审查")

st.markdown("---")

# ==================== 导出功能 ====================
st.subheader("📥 导出审计报告")

col1, col2 = st.columns(2)

with col1:
    if st.button("📥 导出 CSV", use_container_width=True):
        csv = audit_df.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="点击下载 CSV",
            data=csv,
            file_name=f"audit_report_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
        )

with col2:
    if st.button("📥 导出 JSON", use_container_width=True):
        json_data = audit_df.to_json(
            orient="records", force_ascii=False, date_format="iso"
        )
        st.download_button(
            label="点击下载 JSON",
            data=json_data,
            file_name=f"audit_report_{datetime.now().strftime('%Y%m%d')}.json",
            mime="application/json",
        )

# ==================== 侧边栏 ====================
with st.sidebar:
    st.markdown("### ℹ️ 使用说明")
    st.markdown("""
    **交易审计功能：**
    - 分析每笔交易的执行质量
    - 检查合规性（账户 DNA 约束）
    - 生成量化评分（0-100）
    
    **评分标准：**
    - ⭐⭐⭐⭐⭐ 90-100: 优秀
    - ⭐⭐⭐⭐ 75-89: 良好
    - ⭐⭐⭐ 60-74: 一般
    - ⭐⭐ 40-59: 需改进
    - ⭐ <40: 差
    
    **数据来源：**
    - 实际数据来自 libs/execution/post_trade_audit.py
    - 当前为演示数据（TODO: 连接数据库）
    """)

    st.markdown("---")

    st.markdown("### 🔍 快速筛选")
    if st.button("显示全部", use_container_width=True):
        st.session_state.audit_symbol_filter = []
        st.session_state.audit_side_filter = "全部"
        st.rerun()

    if st.button("只看问题交易", use_container_width=True):
        # TODO: 实现筛选逻辑
        st.info("功能开发中...")
