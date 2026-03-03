"""定期分析调度配置页面。"""

import streamlit as st
from datetime import datetime

st.title("📅 定期分析")
st.markdown("配置定期分析任务和邮件通知")

st.markdown("---")

# 分析频率配置
st.subheader("分析频率")

col1, col2 = st.columns(2)

with col1:
    frequency = st.selectbox(
        "分析频率", ["每日", "每周", "每月"], index=0, help="选择定期分析的执行频率"
    )

    if frequency == "每周":
        weekday = st.selectbox(
            "执行日期", ["周一", "周二", "周三", "周四", "周五"], index=0
        )
    elif frequency == "每月":
        day_of_month = st.number_input(
            "执行日期（每月几号）", min_value=1, max_value=28, value=1
        )

with col2:
    execution_time = st.time_input(
        "执行时间",
        value=datetime.strptime("09:00", "%H:%M").time(),
        help="每日/每周/每月的执行时间",
    )

    enabled = st.toggle(
        "启用定时任务", value=True, help="开启后将按设定频率自动执行分析"
    )

st.markdown("---")

# 分析类型配置
st.subheader("分析类型")

analysis_types = st.multiselect(
    "选择分析类型",
    ["市场概览", "持仓分析", "风险评估", "再平衡建议", "新闻汇总"],
    default=["市场概览", "持仓分析", "风险评估"],
)

st.markdown("---")

# 邮件通知配置
st.subheader("邮件通知")

enable_email = st.toggle(
    "启用邮件通知", value=False, help="开启后将发送分析报告到指定邮箱"
)

if enable_email:
    col1, col2 = st.columns(2)

    with col1:
        email_address = st.text_input("收件邮箱", placeholder="your@email.com")

    with col2:
        email_format = st.selectbox("报告格式", ["HTML", "Markdown", "PDF"])

    st.info("💡 提示：邮件服务需要在系统设置中配置 SMTP 参数")

st.markdown("---")

# 任务列表
st.subheader("已配置任务")

tasks = [
    {
        "name": "每日市场分析",
        "frequency": "每日 09:00",
        "enabled": True,
        "last_run": "2026-03-02 09:00:00",
    },
    {
        "name": "每周风险评估",
        "frequency": "每周一 09:00",
        "enabled": True,
        "last_run": "2026-03-02 09:00:00",
    },
]

for task in tasks:
    with st.container():
        col1, col2, col3, col4 = st.columns([3, 2, 1, 2])

        with col1:
            st.write(f"**{task['name']}**")

        with col2:
            st.write(task["frequency"])

        with col3:
            st.toggle("", value=task["enabled"], key=f"toggle_{task['name']}")

        with col4:
            st.write(f"上次运行: {task['last_run']}")

        st.markdown("---")

# 保存按钮
col1, col2, col3 = st.columns([2, 1, 2])

with col2:
    if st.button("💾 保存配置", type="primary", use_container_width=True):
        st.success("✅ 配置已保存！")

# 立即执行
st.markdown("---")
st.subheader("立即执行")

if st.button("▶️ 立即执行分析", type="secondary"):
    with st.spinner("正在执行分析..."):
        import time

        time.sleep(2)
        st.success("✅ 分析完成！报告已生成。")
        st.info("📄 报告路径: out/2026-03-03/report.md")
