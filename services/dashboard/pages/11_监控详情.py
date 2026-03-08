"""系统监控页面 - 健康检查与状态监控。

功能:
- IBKR 连接状态
- OpenBB 状态
- TradingAgents 状态
- Redis/Postgres 状态
- 历史健康记录
"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path
from datetime import datetime, timezone
import logging

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd
from psycopg.rows import dict_row

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="系统监控", page_icon="🔧", layout="wide")

st.title("🔧 系统监控")
st.markdown("系统健康检查与组件状态监控")

st.markdown("---")


@st.cache_data(ttl=30)
def run_health_check() -> dict:
    """运行健康检查。"""
    try:
        from libs.monitoring.health_check import (
            check_ibkr_connection,
            check_openbb_connection,
            check_tradingagents_connection,
            check_redis_connection,
            check_postgres_connection,
        )

        result = {}

        # IBKR 检查
        try:
            ibkr_status = check_ibkr_connection()
            result["ibkr"] = {
                "status": ibkr_status.status,
                "response_time_ms": ibkr_status.latency_ms,
                "message": ibkr_status.message,
            }
        except Exception as e:
            result["ibkr"] = {"status": "unhealthy", "error": str(e)}

        # OpenBB 检查
        try:
            openbb_status = check_openbb_connection()
            result["openbb"] = {
                "status": openbb_status.status,
                "response_time_ms": openbb_status.latency_ms,
                "message": openbb_status.message,
            }
        except Exception as e:
            result["openbb"] = {"status": "unhealthy", "error": str(e)}

        # TradingAgents 检查
        try:
            ta_status = check_tradingagents_connection()
            result["tradingagents"] = {
                "status": ta_status.status,
                "response_time_ms": ta_status.latency_ms,
                "message": ta_status.message,
            }
        except Exception as e:
            result["tradingagents"] = {"status": "unhealthy", "error": str(e)}

        # Redis 检查
        try:
            redis_status = check_redis_connection()
            result["redis"] = {
                "status": redis_status.status,
                "response_time_ms": redis_status.latency_ms,
                "message": redis_status.message,
            }
        except Exception as e:
            result["redis"] = {"status": "unhealthy", "error": str(e)}

        # PostgreSQL 检查
        try:
            db_status = check_postgres_connection()
            result["database"] = {
                "status": db_status.status,
                "response_time_ms": db_status.latency_ms,
                "message": db_status.message,
            }
        except Exception as e:
            result["database"] = {"status": "unhealthy", "error": str(e)}

        return result
    except Exception as e:
        logger.error(f"健康检查失败：{e}")
        return {"error": str(e)}


# ==================== 运行健康检查 ====================
st.subheader("📊 系统健康状态")

col1, col2 = st.columns([1, 3])

with col1:
    if st.button("🔄 刷新检查", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

with col2:
    last_check = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.write(f"**最后检查**: {last_check}")

# 获取健康状态
health_status = run_health_check()

if "error" in health_status:
    st.error(f"❌ 健康检查失败：{health_status['error']}")
else:
    # 总体状态
    total_checks = len(health_status)
    passed_checks = sum(
        1
        for v in health_status.values()
        if isinstance(v, dict) and v.get("status") == "healthy"
    )

    if passed_checks == total_checks:
        st.success(f"✅ 所有组件正常 ({passed_checks}/{total_checks})")
    else:
        st.warning(
            f"⚠️ {total_checks - passed_checks} 个组件异常 ({passed_checks}/{total_checks})"
        )

st.markdown("---")

# ==================== 组件状态详情 ====================
st.subheader("🔍 组件详情")

# IBKR 状态
st.markdown("#### IBKR 连接")
if "ibkr" in health_status and isinstance(health_status["ibkr"], dict):
    ibkr_status = health_status["ibkr"]

    col1, col2, col3 = st.columns(3)

    with col1:
        status_emoji = "✅" if ibkr_status.get("status") == "healthy" else "❌"
        st.metric("状态", f"{status_emoji} {ibkr_status.get('status', 'unknown')}")

    with col2:
        st.metric("响应时间", f"{ibkr_status.get('response_time_ms', 'N/A')}ms")

    with col3:
        st.metric("账户", ibkr_status.get("account_id", "N/A"))

    if ibkr_status.get("error"):
        st.error(f"错误：{ibkr_status['error']}")
else:
    st.info("IBKR 状态检查不可用")

st.markdown("---")

# OpenBB 状态
st.markdown("#### OpenBB 数据源")
if "openbb" in health_status and isinstance(health_status["openbb"], dict):
    openbb_status = health_status["openbb"]

    col1, col2 = st.columns(2)

    with col1:
        status_emoji = "✅" if openbb_status.get("status") == "healthy" else "❌"
        st.metric("状态", f"{status_emoji} {openbb_status.get('status', 'unknown')}")

    with col2:
        st.metric("响应时间", f"{openbb_status.get('response_time_ms', 'N/A')}ms")

    if openbb_status.get("error"):
        st.error(f"错误：{openbb_status['error']}")
else:
    st.info("OpenBB 状态检查不可用")

st.markdown("---")

# TradingAgents 状态
st.markdown("#### TradingAgents AI")
if "tradingagents" in health_status and isinstance(
    health_status["tradingagents"], dict
):
    ta_status = health_status["tradingagents"]

    col1, col2, col3 = st.columns(3)

    with col1:
        status_emoji = "✅" if ta_status.get("status") == "healthy" else "❌"
        st.metric("状态", f"{status_emoji} {ta_status.get('status', 'unknown')}")

    with col2:
        st.metric("Provider", ta_status.get("provider", "N/A"))

    with col3:
        st.metric("响应时间", f"{ta_status.get('response_time_ms', 'N/A')}ms")

    if ta_status.get("error"):
        st.error(f"错误：{ta_status['error']}")
else:
    st.info("TradingAgents 状态检查不可用")

st.markdown("---")

# Database 状态
st.markdown("#### 数据库 (PostgreSQL)")
if "database" in health_status and isinstance(health_status["database"], dict):
    db_status = health_status["database"]

    col1, col2, col3 = st.columns(3)

    with col1:
        status_emoji = "✅" if db_status.get("status") == "healthy" else "❌"
        st.metric("状态", f"{status_emoji} {db_status.get('status', 'unknown')}")

    with col2:
        # 从 message 中解析连接数
        message = db_status.get("message", "")
        connections_display = "N/A"
        if "(" in message and ")" in message:
            # 格式："Connected (2/15 active)"
            conn_info = message.split("(")[1].split(")")[0]
            connections_display = conn_info

        st.metric("连接数", connections_display)

    with col3:
        st.metric("响应时间", f"{db_status.get('response_time_ms', 'N/A')}ms")

    if db_status.get("error"):
        st.error(f"错误：{db_status['error']}")
else:
    st.info("数据库状态检查不可用")

st.markdown("---")

# Redis 状态
st.markdown("#### 缓存 (Redis)")
if "redis" in health_status and isinstance(health_status["redis"], dict):
    redis_status = health_status["redis"]

    col1, col2, col3 = st.columns(3)

    with col1:
        status_emoji = "✅" if redis_status.get("status") == "healthy" else "❌"
        st.metric("状态", f"{status_emoji} {redis_status.get('status', 'unknown')}")

    with col2:
        st.metric("内存使用", redis_status.get("memory_used", "N/A"))

    with col3:
        st.metric("响应时间", f"{redis_status.get('response_time_ms', 'N/A')}ms")

    if redis_status.get("error"):
        st.error(f"错误：{redis_status['error']}")
else:
    st.info("Redis 状态检查不可用")

st.markdown("---")

# ==================== 健康历史 ====================
st.subheader("📜 健康历史")

# 从数据库读取健康历史记录
try:
    from libs.db import repo as db_repo
    from libs.db.connection import get_connection

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT 
                    component_name,
                    status,
                    response_time_ms,
                    checked_at
                FROM health_checks
                WHERE checked_at >= NOW() - INTERVAL '24 hours'
                ORDER BY checked_at DESC
                LIMIT 100
            """)
            health_history = cur.fetchall()

    if health_history:
        # 转换为 DataFrame 并透视
        history_df = pd.DataFrame(health_history)
        history_df["checked_at"] = pd.to_datetime(history_df["checked_at"])
        history_df["时间"] = history_df["checked_at"].dt.strftime("%H:%M")

        # 按组件透视
        pivot_df = history_df.pivot_table(
            index="时间", columns="component_name", values="status", aggfunc="first"
        ).reset_index()

        # 格式化状态显示
        status_map = {"healthy": "✅", "degraded": "⚠️", "unhealthy": "❌"}
        for col in pivot_df.columns:
            if col != "时间":
                pivot_df[col] = pivot_df[col].map(status_map)

        st.dataframe(pivot_df, use_container_width=True, hide_index=True)

        # 响应时间趋势图
        st.markdown("#### 响应时间趋势")

        latency_df = history_df.pivot_table(
            index="checked_at",
            columns="component_name",
            values="response_time_ms",
            aggfunc="first",
        ).reset_index()

        if not latency_df.empty:
            st.line_chart(
                latency_df.set_index("checked_at"),
                x_label="时间",
                y_label="响应时间 (ms)",
                height=300,
            )
    else:
        st.info("暂无健康历史记录。系统将持续监控并记录健康状态。")

except Exception as e:
    st.info(f"健康历史记录功能开发中... ({str(e)})")

st.markdown("---")

# ==================== 侧边栏 ====================
with st.sidebar:
    st.markdown("### ⚙️ 监控配置")

    st.markdown("**检查间隔**:")
    check_interval = st.selectbox(
        "自动刷新", ["手动", "30 秒", "1 分钟", "5 分钟"], index=0
    )

    st.markdown("---")

    st.markdown("**通知设置**:")
    email_alerts = st.checkbox("邮件告警", value=False)
    webhook_alerts = st.checkbox("Webhook 告警", value=False)

    st.markdown("---")

    st.markdown("**说明**:")
    st.markdown("""
**状态说明**:
- ✅ 健康：组件正常工作
- ⚠️ 警告：性能下降但不影响使用
- ❌ 异常：组件不可用

**响应时间**:
- <100ms: 优秀
- 100-500ms: 良好
- >500ms: 需优化
""")

    st.markdown("---")

    if st.button("📥 导出检查报告", use_container_width=True):
        st.info("导出功能开发中...")
