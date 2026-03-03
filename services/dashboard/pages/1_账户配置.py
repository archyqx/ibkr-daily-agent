"""IBKR 账户配置页面。"""

import streamlit as st
import yaml
from pathlib import Path

st.title("⚙️ 账户配置")
st.markdown("配置 IBKR Gateway 连接参数和账户信息")

st.markdown("---")

# 加载现有配置
config_path = Path("configs/account_dna.yaml")
if config_path.exists():
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
else:
    config = {}

# 账户基本信息
st.subheader("账户信息")

col1, col2 = st.columns(2)

with col1:
    account_id = st.text_input(
        "账户 ID",
        value=config.get("account", {}).get("id", "paper-001"),
        help="IBKR 账户 ID，Paper 账户通常以 DU 开头",
    )

    base_currency = st.selectbox(
        "基础货币",
        ["USD", "CNY", "EUR", "GBP", "JPY"],
        index=["USD", "CNY", "EUR", "GBP", "JPY"].index(
            config.get("account", {}).get("base_currency", "USD")
        ),
    )

with col2:
    timezone = st.selectbox(
        "时区",
        ["America/New_York", "Asia/Shanghai", "Europe/London", "Asia/Tokyo"],
        index=[
            "America/New_York",
            "Asia/Shanghai",
            "Europe/London",
            "Asia/Tokyo",
        ].index(config.get("account", {}).get("timezone", "America/New_York")),
    )

    paper_mode = st.toggle(
        "模拟交易模式",
        value=config.get("account", {}).get("broker", {}).get("paper", True),
        help="开启后使用模拟交易环境，关闭则使用真实交易环境",
    )

# IBKR Gateway 配置
st.subheader("IBKR Gateway 配置")

col1, col2, col3 = st.columns(3)

broker_config = config.get("account", {}).get("broker", {}).get("ibkr", {})

with col1:
    gateway_host = st.text_input(
        "Gateway Host",
        value=broker_config.get("gateway_host", "127.0.0.1"),
        help="IBKR Gateway 主机地址",
    )

with col2:
    default_port = 4001 if paper_mode else 4002
    gateway_port = st.number_input(
        "Gateway Port",
        value=broker_config.get("gateway_port", default_port),
        min_value=1,
        max_value=65535,
        help="Paper=4001, Live=4002",
    )

with col3:
    client_id = st.number_input(
        "Client ID", value=1, min_value=0, max_value=9999, help="客户端唯一标识"
    )

# 连接测试
st.markdown("---")
st.subheader("连接测试")

if st.button("🔗 测试连接", type="primary"):
    with st.spinner("正在连接..."):
        try:
            from ib_async import IB

            ib = IB()
            ib.connect(gateway_host, gateway_port, clientId=client_id)
            accounts = ib.managedAccounts()
            ib.disconnect()
            st.success(f"✅ 连接成功！发现账户: {accounts}")
        except Exception as e:
            st.error(f"❌ 连接失败: {e}")

# 保存配置
st.markdown("---")

if st.button("💾 保存配置", type="secondary"):
    new_config = {
        "account": {
            "id": account_id,
            "base_currency": base_currency,
            "timezone": timezone,
            "broker": {
                "paper": paper_mode,
                "ibkr": {"gateway_host": gateway_host, "gateway_port": gateway_port},
            },
        }
    }

    # 合并现有配置
    if config:
        config.update(new_config)
        new_config = config

    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(new_config, f, allow_unicode=True, default_flow_style=False)

    st.success(f"✅ 配置已保存到 {config_path}")

# 显示当前配置
with st.expander("📋 查看当前配置"):
    st.json(config if config else {"message": "暂无配置文件"})
