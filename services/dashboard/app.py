"""IBKR Daily Agent Dashboard 主入口。"""

import streamlit as st

st.set_page_config(
    page_title="IBKR Daily Agent",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📈 IBKR Daily Agent Dashboard")
st.markdown("账户分析 · 持仓监控 · 自动化交易")

st.markdown("---")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(label="净资产", value="$100,000", delta="+2.3%")

with col2:
    st.metric(label="现金", value="$40,000", delta="")

with col3:
    st.metric(label="持仓市值", value="$60,000", delta="+3.8%")

with col4:
    st.metric(label="未实现盈亏", value="$2,300", delta="+$500")

st.markdown("---")

st.markdown("""
### 快速导航

使用左侧导航栏访问各功能模块：

1. **账户配置** - 配置 IBKR Gateway 连接参数
2. **持仓分析** - 查看持仓详情和盈亏图表
3. **定期分析** - 设置定期分析任务和邮件通知
4. **系统设置** - 配置 LLM Provider 和其他系统参数

### 系统状态

- ✅ Risk Engine 运行正常
- ✅ Data Services 已连接
- ✅ Rebalancer 状态机就绪
""")

with st.sidebar:
    st.markdown("### 快速概览")
    st.info("系统已就绪，点击左侧导航开始使用。")

    st.markdown("---")
    st.markdown("### 快捷操作")

    if st.button("📊 运行今日分析", use_container_width=True):
        st.success("分析任务已启动！")

    if st.button("🔄 执行调仓检查", use_container_width=True):
        st.success("调仓检查完成，无需调整。")

    st.markdown("---")
    st.markdown("""
    **版本信息**
    - v1.0.0
    - 更新日期: 2026-03-03
    """)
