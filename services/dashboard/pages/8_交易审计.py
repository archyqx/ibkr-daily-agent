"""交易审计页面 - 执行质量分析与合规审计。"""

# pyright: reportMissingImports=false

from datetime import UTC, datetime, timedelta

import pandas as pd
import streamlit as st

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.dashboard.utils.account_utils import (  # noqa: E402
    render_global_account_selector,
    render_real_account_watermark_if_needed,
)

render_real_account_watermark_if_needed()

st.title("📊 交易审计")
st.markdown("分析交易执行质量、合规性和绩效归因")

selected_account = render_global_account_selector()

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
    end_date = st.date_input("结束日期", value=datetime.now().date(), key="audit_end_date")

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
            "timestamp": datetime.now(UTC) - timedelta(days=1),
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
            "timestamp": datetime.now(UTC) - timedelta(days=2),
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
            "timestamp": datetime.now(UTC) - timedelta(days=3),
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
    compliance_rate = (audit_df["compliance_passed"].mean() * 100) if total_trades > 0 else 0
    st.metric("合规率", f"{compliance_rate:.1f}%")

with col4:
    excellent_rate = (
        (audit_df["slippage_quality"] == "excellent").mean() * 100 if total_trades > 0 else 0
    )
    st.metric("优秀滑点率", f"{excellent_rate:.1f}%")

with col5:
    poor_rate = (audit_df["slippage_quality"] == "poor").mean() * 100 if total_trades > 0 else 0
    st.metric("差滑点率", f"{poor_rate:.1f}%")

st.markdown("---")

# ==================== 审计明细 ====================
st.subheader("📋 审计明细")

# 格式化显示（保留原始数值列用于样式）
display_df = audit_df.copy()
display_df["timestamp"] = display_df["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
display_df["slippage_pct"] = display_df["slippage_pct"].apply(lambda x: f"{x:.2f}%")
display_df["filled_amount"] = display_df["filled_amount"].apply(lambda x: f"${x:,.2f}")
display_df["overall_score_display"] = display_df["overall_score"].apply(lambda x: f"{x:.0f}")


# 合规状态详细显示
def format_compliance(row):
    """格式化合规状态，显示详细信息。"""
    if row.get("compliance_passed", True):
        return "✅ 通过"
    else:
        # 获取违规详情
        violations = row.get("compliance_violations", [])
        if violations:
            return f"❌ 违规 ({len(violations)}项)"
        else:
            return "❌ 未通过"


display_df["合规详情"] = display_df.apply(format_compliance, axis=1)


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


def color_compliance(val):
    """合规状态颜色。"""
    if "✅" in val:
        return "color: green; font-weight: bold"
    elif "❌" in val:
        return "color: red; font-weight: bold"
    else:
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
        "compliance_passed": "合规状态",
        "overall_score": "评分",
    }
)

# 添加合规详情列
display_df["合规详情"] = display_df.apply(format_compliance, axis=1)

# 选择显示列
display_cols = [
    "时间",
    "标的",
    "方向",
    "数量",
    "限价",
    "成交价",
    "滑点",
    "滑点质量",
    "合规详情",
    "评分",
]

# 应用样式
styled_display = (
    display_df[display_cols]
    .style.applymap(color_score, subset=["评分"])
    .applymap(color_compliance, subset=["合规详情"])
)

# 显示数据
st.dataframe(styled_display, use_container_width=True, height=400)

# 详情查看功能
st.markdown("")
if st.button("🔍 查看详情", key="view_audit_details"):
    selected_idx = st.selectbox(
        "选择交易记录",
        options=range(len(audit_df)),
        format_func=lambda x: (
            f"{audit_df.iloc[x]['symbol']} {audit_df.iloc[x]['side']} @ ${audit_df.iloc[x]['filled_price']:.2f} ({audit_df.iloc[x]['timestamp'].strftime('%Y-%m-%d %H:%M')})"
        ),
    )

    if selected_idx is not None:
        trade = audit_df.iloc[selected_idx]

        # 完整审计详情
        with st.expander("📊 完整审计详情", expanded=True):
            col1, col2, col3 = st.columns(3)

            with col1:
                st.markdown("**基本信息**")
                st.write(f"- 时间：{trade['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}")
                st.write(f"- 标的：{trade['symbol']}")
                st.write(f"- 方向：{trade['side']}")
                st.write(f"- 数量：{trade['quantity']}股")
                st.write(f"- 限价：${trade['limit_price']:.2f}")

            with col2:
                st.markdown("**执行信息**")
                st.write(f"- 成交价：${trade['filled_price']:.2f}")
                st.write(f"- 成交金额：${trade['filled_amount']:,.2f}")
                st.write(f"- 滑点：{trade['slippage_pct'] * 100:.2f}%")
                st.write(f"- 滑点质量：{trade['slippage_quality']}")

            with col3:
                st.markdown("**审计评分**")
                st.write(f"- 综合评分：{trade['overall_score']:.0f}/100")
                st.write(f"- 合规状态：{'✅ 通过' if trade['compliance_passed'] else '❌ 未通过'}")

            st.markdown("---")

            # 合规详情
            st.markdown("**合规模块详情**")
            if trade.get("compliance_passed", True):
                st.success("✅ 所有 DNA 合规检查通过")
            else:
                st.error("❌ 存在合规违规")
                violations = trade.get("compliance_violations", [])
                if violations:
                    for i, violation in enumerate(violations, 1):
                        st.error(f"**违规 {i}**: {violation}")

            # 滑点分析
            st.markdown("**滑点分析**")
            if trade["slippage_quality"] == "excellent":
                st.success(f"✅ 优秀滑点：{trade['slippage_pct'] * 100:.2f}%")
            elif trade["slippage_quality"] == "good":
                st.info(f"✅ 良好滑点：{trade['slippage_pct'] * 100:.2f}%")
            else:
                st.warning(f"⚠️ 较差滑点：{trade['slippage_pct'] * 100:.2f}%")

            # 原始数据
            with st.expander("📄 原始审计数据"):
                st.json(trade.to_dict())

# 指标解释
with st.expander("❓ 指标说明", expanded=False):
    st.markdown("""
**时间**: 交易执行时间
**标的**: 交易标的代码
**方向**: 买入 (buy) / 卖出 (sell)
**数量**: 交易股数
**限价**: 委托限价 (USD)
**成交价**: 实际成交价格 (USD)
**成交金额**: 成交总金额 (数量 × 成交价)
**滑点**: 实际成交价与预期价的偏差百分比
**滑点质量**: 滑点评价（✅ 优秀 / ⚠️ 一般 / ❌ 较差）
**合规**: DNA 合规检查是否通过
**评分**: 综合评分 (0-100，基于滑点、合规、执行效率等)
""")

st.markdown("---")

# ==================== 问题交易 ====================
if (audit_df["overall_score"] < 75).any():
    st.subheader("⚠️ 问题交易")

    problem_trades = audit_df[audit_df["overall_score"] < 75]

    for _idx, row in problem_trades.iterrows():
        # 根据问题严重程度选择 emoji
        severity_emoji = (
            "🔴" if row["overall_score"] < 50 else "🟠" if row["overall_score"] < 65 else "🟡"
        )

        with st.expander(
            f"{severity_emoji} {row['symbol']} {row['side']} - 评分{row['overall_score']:.0f} ({row['timestamp'].strftime('%Y-%m-%d %H:%M')})"
        ):
            col1, col2, col3 = st.columns(3)

            with col1:
                st.markdown("**基本信息**")
                st.write(f"- 时间：{row['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}")
                st.write(f"- 标的：{row['symbol']}")
                st.write(f"- 方向：{row['side']}")
                st.write(f"- 数量：{row['quantity']}股")

            with col2:
                st.markdown("**执行信息**")
                st.write(f"- 限价：${row['limit_price']:.2f}")
                st.write(f"- 成交价：${row['filled_price']:.2f}")
                st.write(f"- 成交金额：${row['filled_amount']:,.2f}")

            with col3:
                st.markdown("**审计结果**")
                st.write(f"- 滑点：{row['slippage_pct'] * 100:.2f}%")
                st.write(f"- 滑点质量：{row['slippage_quality']}")
                st.write(f"- 综合评分：{row['overall_score']:.0f}/100")

            st.markdown("---")

            # 问题详情
            st.markdown("**问题分析**")

            # 合规问题
            if not row.get("compliance_passed", True):
                st.error("**❌ 合规违规**")
                violations = row.get("compliance_violations", [])
                if violations:
                    for i, violation in enumerate(violations, 1):
                        st.error(f"**违规 {i}**: {violation}")
                else:
                    st.error("- DNA 合规检查未通过（具体原因未记录）")

            # 滑点问题
            if row["slippage_quality"] == "poor":
                st.warning(f"**⚠️ 滑点较差**: {row['slippage_pct'] * 100:.2f}%")
            elif row["slippage_quality"] == "fair":
                st.info(f"**ℹ️ 滑点一般**: {row['slippage_pct'] * 100:.2f}%")

            # 评分问题
            if row["overall_score"] < 50:
                st.error("**🔴 严重问题**: 综合评分低于 50 分")
            elif row["overall_score"] < 65:
                st.warning("**🟠 中度问题**: 综合评分低于 65 分")
            else:
                st.info("**🟡 轻微问题**: 综合评分低于 75 分")

            # 改进建议
            st.markdown("**改进建议**")
            suggestions = []

            if not row.get("compliance_passed", True):
                suggestions.append("- 检查 DNA 合规规则，确保下次交易符合账户约束")

            if row["slippage_quality"] in ["poor", "fair"]:
                suggestions.append("- 考虑使用限价单而非市价单，减少滑点损失")
                suggestions.append("- 避免在流动性低的时间段交易")

            if row["overall_score"] < 65:
                suggestions.append("- 综合评估交易执行质量，优化交易策略")

            for suggestion in suggestions:
                st.info(suggestion)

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
        json_data = audit_df.to_json(orient="records", force_ascii=False, date_format="iso")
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
