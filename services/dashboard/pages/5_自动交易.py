"""自动交易控制页面。"""

# pyright: reportMissingImports=false

from pathlib import Path
from datetime import date

import streamlit as st
import yaml

from libs.alerts import AlertChannels, AlertDispatcher
from libs.execution.auto_control import AutoTradingController
from libs.rebalancer.auto_invest import AutoInvestPlanner, InvestFrequency, InvestStatus

st.title("🤖 自动交易控制")
st.markdown("配置自动交易开关、限额和告警设置")

if "auto_invest_planner" not in st.session_state:
    st.session_state.auto_invest_planner = AutoInvestPlanner()
planner: AutoInvestPlanner = st.session_state.auto_invest_planner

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

st.subheader("📆 自动定投调仓")

with st.expander("创建定投计划", expanded=False):
    col_ai_1, col_ai_2 = st.columns(2)
    with col_ai_1:
        ai_name = st.text_input("计划名称", value="每周定投QQQM")
        ai_symbol = st.selectbox("标的", ["QQQM", "SPY", "SGOV"], key="ai_symbol")
        ai_amount = st.number_input(
            "每次金额 (USD)", min_value=100.0, value=1000.0, step=100.0
        )
    with col_ai_2:
        ai_frequency = st.selectbox(
            "频率",
            [
                InvestFrequency.DAILY.value,
                InvestFrequency.WEEKLY.value,
                InvestFrequency.BIWEEKLY.value,
                InvestFrequency.MONTHLY.value,
            ],
            index=1,
        )
        ai_start_date = st.date_input("开始日期", value=date.today())
        ai_max_exec = st.number_input(
            "最大执行次数（0=无限）", min_value=0, value=0, step=1
        )

    if st.button("➕ 创建定投计划", use_container_width=True):
        plan = planner.create_plan(
            name=ai_name,
            symbol=ai_symbol,
            amount_usd=float(ai_amount),
            frequency=InvestFrequency(ai_frequency),
            start_date=ai_start_date,
            max_executions=(None if ai_max_exec == 0 else int(ai_max_exec)),
        )
        st.success(f"已创建计划：{plan.name}")

plans = planner.list_plans()
if plans:
    plan_rows = []
    for p in plans:
        plan_rows.append(
            {
                "plan_id": str(p.plan_id)[:8],
                "名称": p.name,
                "标的": p.symbol,
                "金额": f"${p.amount_usd:,.2f}",
                "频率": p.frequency.value,
                "状态": p.status.value,
                "已执行": p.executed_count,
                "总投入": f"${p.total_invested:,.2f}",
                "下次执行": p.get_next_execution_date(),
            }
        )
    st.dataframe(plan_rows, use_container_width=True, hide_index=True)

    due_today = planner.get_plans_to_execute(date.today())
    if due_today:
        st.warning(f"今日待执行定投计划：{len(due_today)} 个")
        for p in due_today:
            col_run_1, col_run_2 = st.columns([3, 1])
            with col_run_1:
                st.write(f"- {p.name} ({p.symbol}) / ${p.amount_usd:,.2f}")
            with col_run_2:
                if st.button("模拟执行", key=f"exec_{p.plan_id}"):
                    fake_price = 100.0
                    shares = p.amount_usd / fake_price
                    planner.record_execution(
                        p.plan_id,
                        executed_shares=shares,
                        executed_price=fake_price,
                        status="success",
                    )
                    st.success(f"已执行 {p.name}，买入 {shares:.4f} 股")
else:
    st.info("暂无定投计划")

st.markdown("---")

st.subheader("告警配置")
alerts = config.get("alerts", {})
col1, col2 = st.columns(2)

email_recipients = "\n".join(alerts.get("email", {}).get("recipients", []))
webhook_url = str(alerts.get("webhook", {}).get("url", "") or "")

if "alert_dispatcher" not in st.session_state:
    channels = AlertChannels(
        in_app=True,
        email_enabled=bool(alerts.get("email", {}).get("enabled", False)),
        webhook_enabled=bool(alerts.get("webhook", {}).get("enabled", False)),
    )
    st.session_state.alert_dispatcher = AlertDispatcher(channels=channels)
dispatcher: AlertDispatcher = st.session_state.alert_dispatcher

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

        dispatcher.set_channels(
            AlertChannels(
                in_app=True,
                email_enabled=bool(email_enabled),
                webhook_enabled=bool(webhook_enabled),
            )
        )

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

st.markdown("---")
st.subheader("🚨 多重告警机制")

channels = dispatcher.channel_status()
col_a1, col_a2, col_a3 = st.columns(3)
with col_a1:
    st.metric("站内告警", "启用" if channels["in_app"] else "关闭")
with col_a2:
    st.metric("邮件告警", "启用" if channels["email"] else "关闭")
with col_a3:
    st.metric("Webhook 告警", "启用" if channels["webhook"] else "关闭")

col_b1, col_b2, col_b3 = st.columns(3)
with col_b1:
    if st.button("测试大额交易告警", use_container_width=True):
        evt = dispatcher.send_trade_alert(float(large_trade) + 5000, float(large_trade))
        if evt:
            st.warning(f"{evt.title}：{evt.message}")
with col_b2:
    if st.button("测试单日亏损告警", use_container_width=True):
        evt = dispatcher.send_loss_alert(float(daily_loss) + 1.0, float(daily_loss))
        if evt:
            st.error(f"{evt.title}：{evt.message}")
with col_b3:
    if st.button("测试风控拒绝告警", use_container_width=True):
        evt = dispatcher.send_risk_reject_alert("超过单笔限额")
        st.error(f"{evt.title}：{evt.message}")

events = dispatcher.list_events()
if events:
    st.caption("最近告警")
    st.dataframe(
        [
            {
                "时间": e.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "级别": e.level.value,
                "标题": e.title,
                "内容": e.message,
            }
            for e in reversed(events[-20:])
        ],
        use_container_width=True,
        hide_index=True,
    )
