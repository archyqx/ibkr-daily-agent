"""自动交易控制页面。"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path
from datetime import date
import re

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import yaml
import pandas as pd

from libs.alerts import AlertChannels, AlertDispatcher
from libs.db.repo import latest_positions_snapshot
from libs.execution.auto_control import AutoTradingController
from libs.rebalancer.auto_invest import AutoInvestPlanner, InvestFrequency, InvestStatus
from libs.settings import get_settings

st.title("🤖 自动交易控制")
st.markdown("配置自动交易开关、限额和告警设置")

if "auto_invest_planner" not in st.session_state:
    st.session_state.auto_invest_planner = AutoInvestPlanner()
planner: AutoInvestPlanner = st.session_state.auto_invest_planner


@st.cache_data(ttl=3600)
def get_default_symbols() -> list[str]:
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
    symbols = list(base)
    try:
        settings = get_settings()
        if settings.ibkr_account_id:
            snaps = latest_positions_snapshot(settings.ibkr_account_id)
            for p in snaps:
                s = str(p.symbol).upper().strip()
                if s and s not in symbols:
                    symbols.append(s)
    except Exception:
        pass
    return symbols


@st.cache_data(ttl=1800)
def search_symbols_from_yfinance(query: str) -> list[dict[str, str]]:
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


st.markdown("---")

config_path = Path("configs/account_dna.yaml")
if config_path.exists():
    with open(config_path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}
else:
    config = {}

auto_config = config.get("auto_trading", {})

# 检查账户绑定状态
settings = get_settings()
account_bound = bool(settings.ibkr_account_id)

st.subheader("全局开关")

# 账户绑定检查 - 如果未绑定账户，显示警告并禁用自动交易
if not account_bound:
    st.error(
        """
        ### ⚠️ 未绑定交易账户
        
        **在启用自动交易前，必须先完成账户绑定！**
        
        请前往：
        1. ⚙️ **账户配置** 页面
        2. 填写 **账户 ID**（如 `DU123456` 或真实账户）
        3. 点击 **💾 保存配置**
        4. 返回本页面启用自动交易
        
        **当前状态**: 未绑定账户
        """
    )
    # 强制禁用自动交易
    global_enabled = st.toggle(
        "启用自动交易",
        value=False,
        disabled=True,
        help="⚠️ 请先在账户配置页面绑定账户 ID",
    )
    confirmation_required = st.toggle(
        "大额交易需要确认",
        value=False,
        disabled=True,
        help="⚠️ 请先绑定账户",
    )
else:
    # 已绑定账户，显示账户信息并允许配置
    col_acc_info, col_acc_actions = st.columns([3, 1])
    with col_acc_info:
        st.success(f"✅ 已绑定账户：`{settings.ibkr_account_id}`")
    with col_acc_actions:
        # 一键撤单按钮（取消所有未完成挂单）
        if st.button(
            "🚨 一键撤单", key="emergency_cancel_orders", help="紧急取消所有未完成订单"
        ):
            st.session_state.show_cancel_orders_confirm = True

        # 取消绑定账户按钮（隐蔽）
        if st.button("🔓 取消绑定", key="unbind_account", help="取消当前账户绑定"):
            st.session_state.show_unbind_confirm = True

    # 多步确认对话框 - 一键撤单
    if st.session_state.get("show_cancel_orders_confirm", False):
        st.warning(
            """
            ### ⚠️ 确认一键撤单？
            
            **此操作将取消当前账户所有未完成订单（Open Orders）**
            
            - ✅ 取消所有限价单（Limit Orders）
            - ✅ 取消所有市价单（Market Orders）
            - ✅ 取消所有条件单（Stop Orders）
            - ✅ 已成交订单不受影响
            - ✅ 持仓不受影响
            
            **请在下方输入 `CANCEL_ORDERS` 确认：**
            """
        )
        cancel_confirm_text = st.text_input(
            "输入确认码",
            key="cancel_orders_confirm_input",
            placeholder="CANCEL_ORDERS",
        )
        col_confirm1, col_confirm2 = st.columns(2)
        with col_confirm1:
            if st.button(
                "✅ 确认取消所有挂单",
                type="primary",
                key="confirm_cancel_orders_btn",
                disabled=cancel_confirm_text != "CANCEL_ORDERS",
            ):
                try:
                    from libs.broker.ibkr_adapter import IBKRAdapter
                    from libs.settings import get_settings

                    settings = get_settings()
                    adapter = IBKRAdapter(
                        host=settings.ibkr_gateway_host,
                        port=settings.ibkr_gateway_port_auto,
                        client_id=settings.ibkr_client_id,
                    )
                    adapter.connect()

                    # 获取所有未完成订单（使用 openTrades 更准确）
                    open_trades = adapter._ib.openTrades()

                    if not open_trades:
                        st.info("ℹ️ 当前没有未完成的订单")
                    else:
                        cancelled_count = 0
                        failed_orders = []

                        for trade in open_trades:
                            try:
                                # cancelOrder 需要 Order 对象
                                adapter._ib.cancelOrder(trade.order)
                                cancelled_count += 1
                            except Exception as e:
                                symbol = getattr(trade.contract, "symbol", "UNKNOWN")
                                failed_orders.append(f"{symbol}: {str(e)}")

                        # 短暂等待让状态更新
                        adapter._ib.sleep(0.2)

                        # 复查是否还有残留订单
                        remaining = adapter._ib.openTrades()

                        if failed_orders:
                            st.warning(
                                f"⚠️ {len(failed_orders)} 个订单取消失败:\n"
                                + "\n".join(failed_orders)
                            )

                        if remaining:
                            st.warning(f"⚠️ 仍有 {len(remaining)} 个订单未完成取消")
                        else:
                            st.success(
                                f"✅ 已成功取消 {cancelled_count}/{len(open_trades)} 个挂单"
                            )

                    adapter.disconnect()
                except Exception as e:
                    st.error(f"❌ 撤单失败：{str(e)}")

                st.session_state.show_cancel_orders_confirm = False

        with col_confirm2:
            if st.button("取消", key="cancel_orders_cancel_btn"):
                st.session_state.show_cancel_orders_confirm = False

        with col_confirm2:
            if st.button("取消", key="cancel_close_all_btn"):
                st.session_state.show_close_all_confirm = False

    # 多步确认对话框 - 取消绑定
    if st.session_state.get("show_unbind_confirm", False):
        st.warning(
            """
            ### ⚠️ 确认取消账户绑定？
            
            **取消绑定后：**
            - 自动交易将停止
            - 无法查看持仓数据
            - 需要重新绑定才能恢复
            
            **请在下方输入 `UNBIND` 确认：**
            """
        )
        unbind_confirm_text = st.text_input(
            "输入确认码",
            key="unbind_confirm_input",
            placeholder="UNBIND",
        )
        col_confirm1, col_confirm2 = st.columns(2)
        with col_confirm1:
            if st.button(
                "🔓 确认取消绑定",
                type="primary",
                key="confirm_unbind_btn",
                disabled=unbind_confirm_text != "UNBIND",
            ):
                try:
                    from pathlib import Path
                    from libs.settings import get_settings

                    env_file = Path(".env")
                    if not env_file.exists():
                        st.error("❌ .env 文件不存在")
                    else:
                        # 读取 .env 文件，清除 IBKR_ACCOUNT_ID
                        lines = env_file.read_text(encoding="utf-8").splitlines()
                        new_lines = [
                            line
                            for line in lines
                            if not line.strip().startswith("IBKR_ACCOUNT_ID=")
                        ]

                        # 写回 .env 文件
                        env_file.write_text(
                            "\n".join(new_lines) + "\n", encoding="utf-8"
                        )

                        # 清除 settings 缓存
                        get_settings.cache_clear()

                        st.success("✅ 账户绑定已取消，请刷新页面")

                        # 延迟刷新页面
                        import time

                        time.sleep(2)
                        st.rerun()

                except Exception as e:
                    st.error(f"❌ 取消绑定失败：{str(e)}")

                st.session_state.show_unbind_confirm = False

        with col_confirm2:
            if st.button("取消", key="cancel_unbind_btn"):
                st.session_state.show_unbind_confirm = False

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
    long_buy = st.checkbox(
        "买入", value=toggles.get("long_term_buy", True), key="toggle_long_buy"
    )
    long_sell = st.checkbox(
        "卖出", value=toggles.get("long_term_sell", True), key="toggle_long_sell"
    )
    long_rebalance = st.checkbox(
        "调仓",
        value=toggles.get("long_term_rebalance", True),
        key="toggle_long_rebalance",
    )

with col2:
    st.markdown("**短线账户**")
    short_buy = st.checkbox(
        "买入", value=toggles.get("short_term_buy", True), key="toggle_short_buy"
    )
    short_sell = st.checkbox(
        "卖出", value=toggles.get("short_term_sell", True), key="toggle_short_sell"
    )
    short_rebalance = st.checkbox(
        "调仓",
        value=toggles.get("short_term_rebalance", False),
        key="toggle_short_rebalance",
    )

st.markdown("---")

st.subheader("交易限额")
limits = auto_config.get("limits", {})
col1, col2, col3 = st.columns(3)

with col1:
    daily_trade_limit = st.number_input(
        "每日交易次数上限",
        value=int(limits.get("daily_trade_limit", 10)),
        min_value=int(1),
        max_value=int(100),
        step=int(1),
    )

with col2:
    single_trade_max = st.number_input(
        "单笔金额上限 (USD)",
        value=float(limits.get("single_trade_max_usd", 50000)),
        min_value=float(1000),
        step=float(1000),
    )

with col3:
    daily_volume_max = st.number_input(
        "每日交易量上限 (USD)",
        value=float(limits.get("daily_volume_max_usd", 200000)),
        min_value=float(10000),
        step=float(10000),
    )

st.markdown("---")

st.subheader("📆 自动定投调仓")

with st.expander("创建定投计划", expanded=False):
    col_ai_1, col_ai_2 = st.columns(2)
    with col_ai_1:
        ai_name = st.text_input("计划名称", value="每周定投QQQM")

        symbol_query = st.text_input(
            "搜索真实标的（代码/名称）",
            value="",
            key="ai_symbol_query",
            help="例如：AAPL / Apple / SPY / Tesla",
        )
        search_results = (
            search_symbols_from_yfinance(symbol_query) if symbol_query.strip() else []
        )
        default_symbols = get_default_symbols()
        result_map = {item["label"]: item["symbol"] for item in search_results}

        if search_results:
            selected_label = st.selectbox(
                "搜索结果",
                options=list(result_map.keys()),
                key="ai_symbol_search_result",
            )
            ai_symbol = result_map[selected_label]
            st.caption(f"已选：`{ai_symbol}`（来自 yfinance 搜索）")
        else:
            ai_symbol = st.selectbox("标的", default_symbols, key="ai_symbol")
            if symbol_query.strip():
                st.info("未命中搜索结果，已回退到候选标的列表。")

        manual_symbol = st.text_input(
            "手动输入代码（可选）", value="", key="ai_manual_symbol"
        )
        if manual_symbol.strip():
            ai_symbol = manual_symbol.strip().upper()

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
        symbol_clean = str(ai_symbol).strip().upper()
        if not re.fullmatch(r"[A-Z0-9.\-\^=]{1,20}", symbol_clean):
            st.error("标的代码格式不合法，请输入真实交易代码（如 AAPL / SPY / BRK.B）")
            st.stop()

        plan = planner.create_plan(
            name=ai_name,
            symbol=symbol_clean,
            amount_usd=float(ai_amount),
            frequency=InvestFrequency(ai_frequency),
            start_date=ai_start_date,
            max_executions=(None if ai_max_exec == 0 else int(ai_max_exec)),
        )
        st.success(f"已创建计划：{plan.name}")

# 删除确认对话框状态初始化
if "show_delete_confirm" not in st.session_state:
    st.session_state.show_delete_confirm = None
if "delete_force_confirm" not in st.session_state:
    st.session_state.delete_force_confirm = None

plans = planner.list_plans()
if plans:
    # 显示定投计划列表（带删除按钮）
    for i, p in enumerate(plans):
        with st.container():
            col1, col2, col3, col4, col5, col6, col7 = st.columns([2, 2, 1, 1, 1, 1, 1])

            with col1:
                st.write(f"**{p.name}**")
                st.caption(f"ID: {str(p.plan_id)[:8]}")

            with col2:
                st.write(f"{p.symbol}")
                st.caption(f"频率：{p.frequency.value}")

            with col3:
                st.write(f"${p.amount_usd:,.0f}")
                st.caption("每次金额")

            with col4:
                status_emoji = (
                    "🟢"
                    if p.status.value == "active"
                    else "⚪"
                    if p.status.value == "pending"
                    else "🔴"
                )
                st.write(f"{status_emoji} {p.status.value}")

            with col5:
                st.write(f"{p.executed_count}次")
                st.caption(f"总投入：${p.total_invested:,.0f}")

            with col6:
                st.caption(f"下次：{p.get_next_execution_date()}")

            with col7:
                # 删除按钮
                is_active = p.status.value == "active"
                delete_btn = st.button(
                    "🗑️ 删除",
                    key=f"delete_plan_{p.plan_id}",
                    disabled=False,  # 始终允许点击，但会显示不同确认级别
                )

                if delete_btn:
                    st.session_state.show_delete_confirm = p.plan_id

            # 删除确认对话框
            if st.session_state.show_delete_confirm == p.plan_id:
                is_active = p.status.value == "active"

                if is_active:
                    st.error(
                        f"### ⚠️ 确认删除运行中的计划？\n\n**计划名称**: {p.name}\n**标的**: {p.symbol}\n\n**警告**：该计划正在运行中，删除将导致：\n- 未执行的订单将被取消\n- 已投入资金不会自动赎回\n- 删除操作不可恢复\n\n**请在下方输入 `{p.name}` 确认删除**："
                    )

                    delete_confirm_text = st.text_input(
                        "输入计划名称确认",
                        key=f"delete_confirm_input_{p.plan_id}",
                        placeholder=p.name,
                    )

                    col_confirm1, col_confirm2, col_confirm3 = st.columns([1, 1, 2])
                    with col_confirm1:
                        if st.button(
                            "🔥 强制删除",
                            type="primary",
                            key=f"confirm_force_delete_{p.plan_id}",
                            disabled=delete_confirm_text != p.name,
                        ):
                            try:
                                planner.delete_plan(p.plan_id, force=True)
                                st.success("✅ 计划已删除")
                                st.session_state.show_delete_confirm = None
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 删除失败：{str(e)}")
                    with col_confirm2:
                        if st.button("取消", key=f"cancel_delete_{p.plan_id}"):
                            st.session_state.show_delete_confirm = None
                            st.rerun()
                else:
                    st.warning(
                        f"### 确认删除计划？\n\n**计划名称**: {p.name}\n**标的**: {p.symbol}\n\n此操作不可恢复。"
                    )

                    col_confirm1, col_confirm2 = st.columns(2)
                    with col_confirm1:
                        if st.button(
                            "✅ 确认删除",
                            type="primary",
                            key=f"confirm_delete_{p.plan_id}",
                        ):
                            try:
                                planner.delete_plan(p.plan_id, force=False)
                                st.success("✅ 计划已删除")
                                st.session_state.show_delete_confirm = None
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 删除失败：{str(e)}")
                    with col_confirm2:
                        if st.button("取消", key=f"cancel_delete_{p.plan_id}"):
                            st.session_state.show_delete_confirm = None
                            st.rerun()

            st.markdown("---")

    # 今日待执行计划
    due_today = planner.get_plans_to_execute(date.today())
    if due_today:
        st.warning(f"⏰ 今日待执行定投计划：{len(due_today)} 个")
        for p in due_today:
            col_run_1, col_run_2 = st.columns([3, 1])
            with col_run_1:
                st.write(f"- **{p.name}** ({p.symbol}) / ${p.amount_usd:,.2f}")
            with col_run_2:
                if st.button("🎯 模拟执行", key=f"exec_{p.plan_id}"):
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
    st.info("暂无定投计划，请点击上方'创建定投计划'按钮")

st.markdown("---")

# ==================== 定投执行引擎集成 ====================
st.subheader("▶️ 定投执行")

col_exec1, col_exec2 = st.columns([1, 3])

with col_exec1:
    if st.button("🎯 执行今日定投计划", type="primary", use_container_width=True):
        try:
            from libs.rebalancer.auto_invest_engine import (
                AutoInvestEngine,
                ExecutionConfig,
            )

            with st.spinner("正在执行定投计划..."):
                # 初始化执行引擎
                config = ExecutionConfig(
                    retry_attempts=3,
                    retry_delay_seconds=5.0,
                    dry_run=True,  # 默认干跑模式
                )
                engine = AutoInvestEngine(config=config, use_db=True)

                # 获取今日待执行计划
                due_today = planner.get_plans_to_execute(date.today())

                if not due_today:
                    st.info("今日无待执行计划")
                else:
                    st.info(f"发现 {len(due_today)} 个待执行计划")

                    executed_count = 0
                    failed_count = 0

                    for plan in due_today:
                        try:
                            # 执行计划
                            result = engine.execute_plan(plan)

                            if result.success:
                                st.success(
                                    f"✅ {plan.name}: 执行成功，买入 {result.executed_shares:.4f} 股 @ ${result.executed_price:.2f}"
                                )
                                executed_count += 1
                            else:
                                st.error(
                                    f"❌ {plan.name}: 执行失败 - {result.error_message}"
                                )
                                failed_count += 1
                        except Exception as e:
                            st.error(f"❌ {plan.name}: 执行异常 - {str(e)}")
                            failed_count += 1

                    st.markdown(
                        f"**执行完成**: {executed_count} 成功，{failed_count} 失败"
                    )

        except Exception as e:
            st.error(f"❌ 执行失败：{e}")

with col_exec2:
    st.markdown("**执行说明**:")
    st.markdown("""
    - **干跑模式**: 生成订单但不实际执行（安全测试）
    - **生产模式**: 实际连接 IBKR 执行交易
    - **重试机制**: 失败自动重试 3 次
    - **执行时间**: 建议在美股开盘后执行
    """)

# 执行统计
st.markdown("---")

st.subheader("📊 执行统计")

try:
    from libs.rebalancer.auto_invest_engine import AutoInvestEngine, ExecutionConfig

    config = ExecutionConfig(dry_run=True)
    engine = AutoInvestEngine(config=config, use_db=True)

    # 获取执行历史
    history = engine.get_execution_history(limit=50)

    if history:
        # 转换为 DataFrame
        exec_df = pd.DataFrame(
            [
                {
                    "时间": h.executed_at.strftime("%Y-%m-%d %H:%M")
                    if hasattr(h.executed_at, "strftime")
                    else str(h.executed_at),
                    "计划": h.plan_id,
                    "标的": h.symbol,
                    "金额": f"${h.executed_amount:,.2f}",
                    "股数": f"{h.executed_shares:.4f}",
                    "价格": f"${h.executed_price:.2f}",
                    "状态": h.status,
                }
                for h in history
            ]
        )

        st.dataframe(exec_df, use_container_width=True, hide_index=True, height=300)

        # 统计信息
        col1, col2, col3 = st.columns(3)

        with col1:
            total_executed = len(history)
            st.metric("总执行次数", total_executed)

        with col2:
            success_count = len([h for h in history if h.status == "success"])
            st.metric("成功次数", success_count)

        with col3:
            total_amount = sum(
                h.executed_amount for h in history if h.status == "success"
            )
            st.metric("总投入金额", f"${total_amount:,.2f}")
    else:
        st.info("暂无执行记录")

except Exception as e:
    st.info(f"执行统计功能开发中... ({str(e)})")

st.markdown("---")

st.subheader("告警配置")
# alerts 配置已移除，使用默认值
alerts = {}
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
        value=float(conditions.get("large_trade_usd", 10000)),
        min_value=float(1000),
        step=float(1000),
    )

with col2:
    daily_loss = st.number_input(
        "单日亏损告警 (%)",
        value=float(conditions.get("daily_loss_pct", 2.0)),
        min_value=float(0.5),
        max_value=float(10.0),
        step=float(0.5),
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
