"""自动交易控制页面。"""

# pyright: reportMissingImports=false

from pathlib import Path

import streamlit as st
import yaml

from libs.execution.auto_control import AutoTradingController

st.title("🤖 自动交易控制")
st.markdown("配置自动交易开关、限额和告警设置")

st.markdown("---")

config_path = Path("configs/account_dna.yaml")
if config_path.exists():
    with open(config_path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}
else:
    config = {}

auto_config = config.get("auto_trading", {})

st.subheader("全局开关")

global_enabled = st.toggle(
    "启用自动交易",
    value=auto_config.get("enabled", True),
    help="关闭后所有自动交易都将停止",
)

confirmation_required = st.toggle(
    "大额交易需要确认",
    value=auto_config.get("confirmation_required", False),
    help="开启后，超过限额的交易需要手动确认",
)

st.markdown("---")

st.subheader("分类开关")
col1, col2 = st.columns(2)

toggles = auto_config.get("toggles", {})

with col1:
    st.markdown("**长线账户**")
    long_buy = st.checkbox("买入", value=toggles.get("long_term_buy", True))
    long_sell = st.checkbox("卖出", value=toggles.get("long_term_sell", True))
    long_rebalance = st.checkbox("调仓", value=toggles.get("long_term_rebalance", True))

with col2:
    st.markdown("**短线账户**")
    short_buy = st.checkbox("买入", value=toggles.get("short_term_buy", True))
    short_sell = st.checkbox("卖出", value=toggles.get("short_term_sell", True))
    short_rebalance = st.checkbox(
        "调仓", value=toggles.get("short_term_rebalance", False)
    )

st.markdown("---")

st.subheader("交易限额")
limits = auto_config.get("limits", {})
col1, col2, col3 = st.columns(3)

with col1:
    daily_trade_limit = st.number_input(
        "每日交易次数上限",
        value=limits.get("daily_trade_limit", 10),
        min_value=1,
        max_value=100,
    )

with col2:
    single_trade_max = st.number_input(
        "单笔金额上限 (USD)",
        value=limits.get("single_trade_max_usd", 50000),
        min_value=1000,
        step=1000,
    )

with col3:
    daily_volume_max = st.number_input(
        "每日交易量上限 (USD)",
        value=limits.get("daily_volume_max_usd", 200000),
        min_value=10000,
        step=10000,
    )

st.markdown("---")

st.subheader("告警配置")
alerts = config.get("alerts", {})
col1, col2 = st.columns(2)

email_recipients = "\n".join(alerts.get("email", {}).get("recipients", []))
webhook_url = str(alerts.get("webhook", {}).get("url", "") or "")

with col1:
    st.markdown("**邮件通知**")
    email_enabled = st.toggle(
        "启用邮件通知", value=alerts.get("email", {}).get("enabled", False)
    )
    if email_enabled:
        email_recipients = st.text_area("收件人（每行一个）", value=email_recipients)

with col2:
    st.markdown("**Webhook 通知**")
    webhook_enabled = st.toggle(
        "启用 Webhook", value=alerts.get("webhook", {}).get("enabled", False)
    )
    if webhook_enabled:
        webhook_url = st.text_input("Webhook URL", value=webhook_url)

st.markdown("**告警条件**")
conditions = alerts.get("conditions", {})
col1, col2, col3 = st.columns(3)

with col1:
    large_trade = st.number_input(
        "大额交易阈值 (USD)",
        value=conditions.get("large_trade_usd", 10000),
        min_value=1000,
        step=1000,
    )

with col2:
    daily_loss = st.number_input(
        "单日亏损告警 (%)",
        value=conditions.get("daily_loss_pct", 2.0),
        min_value=0.5,
        max_value=10.0,
        step=0.5,
    )

with col3:
    risk_alert = st.checkbox(
        "风控拒绝时告警",
        value=conditions.get("risk_gate_rejected", True),
    )

st.markdown("---")
col1, col2, col3 = st.columns([2, 1, 2])

with col2:
    if st.button("💾 保存配置", type="primary", use_container_width=True):
        new_config = config.copy()
        new_config["auto_trading"] = {
            "enabled": global_enabled,
            "confirmation_required": confirmation_required,
            "toggles": {
                "long_term_buy": long_buy,
                "long_term_sell": long_sell,
                "long_term_rebalance": long_rebalance,
                "short_term_buy": short_buy,
                "short_term_sell": short_sell,
                "short_term_rebalance": short_rebalance,
            },
            "limits": {
                "daily_trade_limit": int(daily_trade_limit),
                "single_trade_max_usd": float(single_trade_max),
                "daily_volume_max_usd": float(daily_volume_max),
            },
        }
        new_config["alerts"] = {
            "email": {
                "enabled": email_enabled,
                "recipients": (
                    [
                        item.strip()
                        for item in email_recipients.split("\n")
                        if item.strip()
                    ]
                    if email_enabled
                    else []
                ),
            },
            "webhook": {
                "enabled": webhook_enabled,
                "url": str(webhook_url).strip() if webhook_enabled else "",
            },
            "conditions": {
                "large_trade_usd": float(large_trade),
                "daily_loss_pct": float(daily_loss),
                "risk_gate_rejected": risk_alert,
            },
        }

        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as file:
            yaml.dump(new_config, file, allow_unicode=True, default_flow_style=False)

        st.success("✅ 配置已保存！")

with st.expander("📊 当前交易状态"):
    controller = AutoTradingController()
    status = controller.get_status()

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "今日交易次数",
            f"{status['daily_trade_count']}/{status['daily_trade_limit']}",
        )

    with col2:
        st.metric(
            "今日交易量",
            f"${status['daily_volume']:,.0f}/${status['daily_volume_limit']:,.0f}",
        )

    with col3:
        st.metric("系统状态", "✅ 运行中" if status["enabled"] else "⏸️ 已暂停")
