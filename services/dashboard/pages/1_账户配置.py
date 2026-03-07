"""IBKR 账户配置页面。"""

# pyright: reportMissingImports=false

import sys
from pathlib import Path
import streamlit as st
import yaml

# 添加项目根目录到路径
ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from libs.settings import get_settings

st.title("⚙️ 账户配置")
st.markdown("配置 IBKR Gateway 连接参数和账户信息")

st.markdown("---")

settings = get_settings()
env_paper_mode = settings.ibkr_mode.lower() == "paper"


def _upsert_env_value(env_path: Path, key: str, value: str) -> None:
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    updated = False
    prefix = f"{key}="
    for idx, line in enumerate(lines):
        if line.startswith(prefix):
            lines[idx] = f"{key}={value}"
            updated = True
            break

    if not updated:
        lines.append(f"{key}={value}")

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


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
        value=settings.ibkr_account_id
        or config.get("account", {}).get("id", "paper-001"),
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

    # 实盘/模拟盘切换（带二次确认）
    mode_label = "🟢 模拟交易模式 (Paper)" if env_paper_mode else "🔴 实盘交易模式 (Live)"
    mode_help = "开启=模拟盘 | 关闭=实盘（危险）"
    
    paper_mode = st.toggle(
        mode_label,
        value=env_paper_mode,
        help=mode_help,
    )
    
    # 如果切换到实盘模式，显示强烈警告并要求二次确认
    if not paper_mode:  # 实盘模式
        st.error("""
        ### ⚠️ 警告：即将切换到实盘交易模式
        
        **关闭模拟交易模式后，所有交易将使用真实资金！**
        
        请确认：
        - ✅ 已充分了解交易风险
        - ✅ 已设置合理的风险限额
        - ✅ 已准备好承担可能的亏损
        
        **实盘交易 ≠ 模拟交易**
        - 模拟盘：虚拟资金，无风险
        - 实盘：真实资金，盈亏自负
        """)
        
        # 二次确认
        confirm_live = st.checkbox(
            "✅ 我已了解风险，确认使用实盘交易",
            key="confirm_live_trading",
            help="必须勾选此项才能启用实盘模式",
        )
        
        if not confirm_live:
            st.warning("⚠️ 请勾选上方确认框以启用实盘模式")
            paper_mode = True  # 强制切回模拟盘

# IBKR Gateway 配置
st.subheader("IBKR Gateway 配置")

col1, col2, col3 = st.columns(3)

broker_config = config.get("account", {}).get("broker", {}).get("ibkr", {})

with col1:
    gateway_host = st.text_input(
        "Gateway Host",
        value=settings.ibkr_gateway_host,
        help="IBKR Gateway 主机地址",
    )

with col2:
    env_port = 4001 if paper_mode else 4002
    gateway_port = st.number_input(
        "Gateway Port",
        value=int(env_port),
        min_value=1,
        max_value=65535,
        disabled=True,
        help=f"从 .env 自动计算：{env_port} (Paper=4001, Live=4002)",
    )

with col3:
    client_id = st.number_input(
        "Client ID",
        value=int(settings.ibkr_client_id),
        min_value=0,
        max_value=9999,
        help="客户端唯一标识",
    )

# 连接测试
st.markdown("---")
st.subheader("连接测试")

if st.button("🔗 测试连接", type="primary"):
    with st.spinner("正在连接..."):
        try:
            from ib_async import IB
            import subprocess

            test_host = str(gateway_host)
            if test_host in ("127.0.0.1", "localhost"):
                try:
                    result = subprocess.run(
                        ["bash", "-c", "ip route | grep default | awk '{print $3}'"],
                        capture_output=True,
                        text=True,
                        timeout=3,
                    )
                    if result.returncode == 0 and result.stdout.strip():
                        wsl_gateway = result.stdout.strip()
                        st.info(
                            f"检测到 WSL 环境，将使用 Windows 主机地址：{wsl_gateway}"
                        )
                        test_host = wsl_gateway
                except Exception:
                    pass

            ib = IB()
            ib.connect(test_host, int(gateway_port), clientId=int(client_id))
            accounts = ib.managedAccounts()
            ib.disconnect()
            st.success(f"✅ 连接成功！发现账户：{accounts}")
        except Exception as e:
            st.error(f"❌ 连接失败：{e}")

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

    env_mode = "paper" if paper_mode else "live"
    env_file = Path(".env")
    _upsert_env_value(env_file, "IBKR_MODE", env_mode)
    _upsert_env_value(env_file, "IBKR_GATEWAY_HOST", str(gateway_host))
    _upsert_env_value(env_file, "IBKR_GATEWAY_PORT", str(int(gateway_port)))
    _upsert_env_value(env_file, "IBKR_CLIENT_ID", str(int(client_id)))
    _upsert_env_value(env_file, "IBKR_ACCOUNT_ID", str(account_id).strip())
    get_settings.cache_clear()

    st.success(f"✅ 配置已保存到 {config_path}，并已同步 .env")

with st.expander("📋 查看并可视化修改当前配置", expanded=True):
    current = config if isinstance(config, dict) else {}

    tab_types, tab_auto, tab_alerts, tab_market, tab_yaml = st.tabs(
        ["账户类型", "自动交易", "告警", "市场数据", "高级 YAML"]
    )

    account_types = current.get("account_types", {})
    long_term = account_types.get("long_term", {})
    short_term = account_types.get("short_term", {})

    with tab_types:
        st.markdown("**长线账户**")
        col_l1, col_l2 = st.columns(2)
        with col_l1:
            lt_enabled = st.toggle(
                "启用长线账户",
                value=bool(long_term.get("enabled", True)),
                key="cfg_lt_enabled",
            )
            lt_name = st.text_input(
                "长线账户名称",
                value=str(long_term.get("name", "长线账户")),
                key="cfg_lt_name",
            )
            lt_desc = st.text_input(
                "长线账户描述",
                value=str(
                    long_term.get("description", "持有周期 > 30天，趋势跟踪策略")
                ),
                key="cfg_lt_desc",
            )
        with col_l2:
            lt_beta = st.number_input(
                "长线 max_beta",
                min_value=0.1,
                max_value=5.0,
                value=float(long_term.get("max_beta", 0.8)),
                step=0.1,
                key="cfg_lt_beta",
            )
            lt_freq = st.selectbox(
                "长线调仓频率",
                ["daily", "weekly", "monthly"],
                index=["daily", "weekly", "monthly"].index(
                    str(long_term.get("rebalance_frequency", "weekly"))
                    if str(long_term.get("rebalance_frequency", "weekly"))
                    in {"daily", "weekly", "monthly"}
                    else "weekly"
                ),
                key="cfg_lt_freq",
            )

        st.markdown("---")
        st.markdown("**短线账户**")
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st_enabled = st.toggle(
                "启用短线账户",
                value=bool(short_term.get("enabled", True)),
                key="cfg_st_enabled",
            )
            st_name = st.text_input(
                "短线账户名称",
                value=str(short_term.get("name", "短线账户")),
                key="cfg_st_name",
            )
            st_desc = st.text_input(
                "短线账户描述",
                value=str(
                    short_term.get("description", "持有周期 ≤ 5天，事件驱动策略")
                ),
                key="cfg_st_desc",
            )
        with col_s2:
            st_beta = st.number_input(
                "短线 max_beta",
                min_value=0.1,
                max_value=5.0,
                value=float(short_term.get("max_beta", 1.5)),
                step=0.1,
                key="cfg_st_beta",
            )
            st_freq = st.selectbox(
                "短线调仓频率",
                ["daily", "weekly", "monthly"],
                index=["daily", "weekly", "monthly"].index(
                    str(short_term.get("rebalance_frequency", "daily"))
                    if str(short_term.get("rebalance_frequency", "daily"))
                    in {"daily", "weekly", "monthly"}
                    else "daily"
                ),
                key="cfg_st_freq",
            )

    auto = current.get("auto_trading", {})
    auto_toggles = auto.get("toggles", {})
    auto_limits = auto.get("limits", {})

    with tab_auto:
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            at_enabled = st.toggle(
                "启用自动交易",
                value=bool(auto.get("enabled", True)),
                key="cfg_at_enabled",
            )
            at_confirm = st.toggle(
                "大额交易需确认",
                value=bool(auto.get("confirmation_required", False)),
                key="cfg_at_confirm",
            )
        with col_a2:
            at_daily_trade_limit = st.number_input(
                "每日交易次数上限",
                min_value=int(1),
                max_value=int(500),
                value=int(auto_limits.get("daily_trade_limit", 10)),
                step=int(1),
                key="cfg_at_daily_trade_limit",
            )
            at_single_trade_max = st.number_input(
                "单笔金额上限 (USD)",
                min_value=float(100),
                value=float(auto_limits.get("single_trade_max_usd", 50000)),
                step=float(100),
                key="cfg_at_single_trade_max",
            )
            at_daily_volume_max = st.number_input(
                "每日交易量上限 (USD)",
                min_value=float(1000),
                value=float(auto_limits.get("daily_volume_max_usd", 200000)),
                step=float(1000),
                key="cfg_at_daily_volume_max",
            )

        st.markdown("**分类开关**")
        col_t1, col_t2 = st.columns(2)
        with col_t1:
            t_long_buy = st.checkbox(
                "长线买入",
                value=bool(auto_toggles.get("long_term_buy", True)),
                key="cfg_t_long_buy",
            )
            t_long_sell = st.checkbox(
                "长线卖出",
                value=bool(auto_toggles.get("long_term_sell", True)),
                key="cfg_t_long_sell",
            )
            t_long_reb = st.checkbox(
                "长线调仓",
                value=bool(auto_toggles.get("long_term_rebalance", True)),
                key="cfg_t_long_reb",
            )
        with col_t2:
            t_short_buy = st.checkbox(
                "短线买入",
                value=bool(auto_toggles.get("short_term_buy", True)),
                key="cfg_t_short_buy",
            )
            t_short_sell = st.checkbox(
                "短线卖出",
                value=bool(auto_toggles.get("short_term_sell", True)),
                key="cfg_t_short_sell",
            )
            t_short_reb = st.checkbox(
                "短线调仓",
                value=bool(auto_toggles.get("short_term_rebalance", False)),
                key="cfg_t_short_reb",
            )

    alerts = current.get("alerts", {})
    alert_email = alerts.get("email", {})
    alert_webhook = alerts.get("webhook", {})
    alert_cond = alerts.get("conditions", {})

    with tab_alerts:
        col_al1, col_al2 = st.columns(2)
        with col_al1:
            al_email_enabled = st.toggle(
                "启用邮件告警",
                value=bool(alert_email.get("enabled", False)),
                key="cfg_al_email_enabled",
            )
            al_email_recipients = st.text_area(
                "邮件接收人（每行一个）",
                value="\n".join(alert_email.get("recipients", [])),
                key="cfg_al_email_recipients",
            )
        with col_al2:
            al_webhook_enabled = st.toggle(
                "启用 Webhook 告警",
                value=bool(alert_webhook.get("enabled", False)),
                key="cfg_al_webhook_enabled",
            )
            al_webhook_url = st.text_input(
                "Webhook URL",
                value=str(alert_webhook.get("url", "")),
                key="cfg_al_webhook_url",
            )

        st.markdown("**告警阈值**")
        col_ac1, col_ac2, col_ac3 = st.columns(3)
        with col_ac1:
            al_large_trade = st.number_input(
                "大额交易阈值 (USD)",
                min_value=float(100),
                value=float(alert_cond.get("large_trade_usd", 10000)),
                step=float(100),
                key="cfg_al_large_trade",
            )
        with col_ac2:
            al_daily_loss = st.number_input(
                "单日亏损阈值 (%)",
                min_value=float(0.1),
                max_value=float(50.0),
                value=float(alert_cond.get("daily_loss_pct", 2.0)),
                step=float(0.1),
                key="cfg_al_daily_loss",
            )
        with col_ac3:
            al_risk_reject = st.toggle(
                "风控拒绝告警",
                value=bool(alert_cond.get("risk_gate_rejected", True)),
                key="cfg_al_risk_reject",
            )

    market_data = current.get("market_data", {})
    yfinance_cfg = market_data.get("yfinance", {})

    with tab_market:
        col_m1, col_m2 = st.columns(2)
        with col_m1:
            yf_enabled = st.toggle(
                "启用 yfinance",
                value=bool(yfinance_cfg.get("enabled", True)),
                key="cfg_yf_enabled",
            )
            yf_benchmark = st.selectbox(
                "默认基准",
                ["SPY", "QQQ", "IWM", "DIA"],
                index=["SPY", "QQQ", "IWM", "DIA"].index(
                    str(yfinance_cfg.get("default_benchmark", "SPY"))
                    if str(yfinance_cfg.get("default_benchmark", "SPY"))
                    in {"SPY", "QQQ", "IWM", "DIA"}
                    else "SPY"
                ),
                key="cfg_yf_benchmark",
            )
        with col_m2:
            yf_lookback = st.number_input(
                "回看天数",
                min_value=60,
                max_value=1000,
                value=int(yfinance_cfg.get("lookback_days", 252)),
                key="cfg_yf_lookback",
            )

    with tab_yaml:
        yaml_text = st.text_area(
            "高级 YAML 编辑（直接修改完整配置）",
            value=yaml.dump(current, allow_unicode=True, default_flow_style=False),
            height=360,
            key="cfg_yaml_text",
        )
        if st.button("🧪 校验并保存 YAML", key="cfg_save_yaml"):
            try:
                parsed = yaml.safe_load(yaml_text) or {}
                if not isinstance(parsed, dict):
                    st.error("配置根节点必须是对象（YAML map）。")
                else:
                    config_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(config_path, "w", encoding="utf-8") as f:
                        yaml.dump(
                            parsed, f, allow_unicode=True, default_flow_style=False
                        )
                    st.success(f"✅ YAML 已保存到 {config_path}")
                    config = parsed
            except Exception as e:
                st.error(f"YAML 解析失败: {e}")

    st.markdown("---")
    if st.button("💾 保存可视化修改", key="cfg_save_visual", type="primary"):
        visual_config = dict(current)
        visual_config["account_types"] = {
            "long_term": {
                "enabled": bool(lt_enabled),
                "name": str(lt_name),
                "description": str(lt_desc),
                "max_beta": float(lt_beta),
                "rebalance_frequency": str(lt_freq),
            },
            "short_term": {
                "enabled": bool(st_enabled),
                "name": str(st_name),
                "description": str(st_desc),
                "max_beta": float(st_beta),
                "rebalance_frequency": str(st_freq),
            },
        }
        visual_config["auto_trading"] = {
            "enabled": bool(at_enabled),
            "confirmation_required": bool(at_confirm),
            "toggles": {
                "long_term_buy": bool(t_long_buy),
                "long_term_sell": bool(t_long_sell),
                "long_term_rebalance": bool(t_long_reb),
                "short_term_buy": bool(t_short_buy),
                "short_term_sell": bool(t_short_sell),
                "short_term_rebalance": bool(t_short_reb),
            },
            "limits": {
                "daily_trade_limit": int(at_daily_trade_limit),
                "single_trade_max_usd": int(at_single_trade_max),
                "daily_volume_max_usd": int(at_daily_volume_max),
            },
        }
        visual_config["alerts"] = {
            "email": {
                "enabled": bool(al_email_enabled),
                "recipients": [
                    line.strip()
                    for line in al_email_recipients.splitlines()
                    if line.strip()
                ],
            },
            "webhook": {
                "enabled": bool(al_webhook_enabled),
                "url": str(al_webhook_url),
            },
            "conditions": {
                "large_trade_usd": int(al_large_trade),
                "daily_loss_pct": float(al_daily_loss),
                "risk_gate_rejected": bool(al_risk_reject),
            },
        }
        visual_config["market_data"] = {
            "yfinance": {
                "enabled": bool(yf_enabled),
                "default_benchmark": str(yf_benchmark),
                "lookback_days": int(yf_lookback),
            }
        }

        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(visual_config, f, allow_unicode=True, default_flow_style=False)
        st.success(f"✅ 可视化配置已保存到 {config_path}")
        config = visual_config

    st.markdown("**当前配置预览**")
    st.json(config if config else {"message": "暂无配置文件"})
