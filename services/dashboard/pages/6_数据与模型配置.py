# pyright: reportMissingImports=false

import importlib.util
import os
import sys
from pathlib import Path

import streamlit as st
import yaml

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

st.title("🧩 数据与模型配置")
st.markdown("集中配置 OpenBB provider、外部 key、TradingAgents 模型参数。")

config_path = Path("configs/account_dna.yaml")
if config_path.exists():
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
else:
    config = {}

api_services = dict(config.get("api_services", {}))
market_data = dict(config.get("market_data", {}))
openbb_cfg = dict(api_services.get("openbb", market_data.get("openbb", {})))
openbb_keys = dict(openbb_cfg.get("api_keys", {}))
ta_cfg = dict(api_services.get("tradingagents", config.get("tradingagents", {})))
fred_cfg = dict(api_services.get("fred", {}))

tab1, tab2, tab3, tab4 = st.tabs(
    ["📡 OpenBB", "🤖 TradingAgents", "🏛️ FRED", "💰 成本统计"]
)

with tab1:
    st.subheader("OpenBB Provider 配置")
    col_obb_1, col_obb_2 = st.columns(2)
    with col_obb_1:
        openbb_enabled = st.toggle(
            "启用 OpenBB 行情层",
            value=bool(openbb_cfg.get("enabled", True)),
        )
        openbb_provider = st.selectbox(
            "主 provider",
            ["yfinance", "tiingo", "iex", "polygon", "fmp", "stooq"],
            index=["yfinance", "tiingo", "iex", "polygon", "fmp", "stooq"].index(
                str(openbb_cfg.get("provider", "yfinance"))
                if str(openbb_cfg.get("provider", "yfinance"))
                in {"yfinance", "tiingo", "iex", "polygon", "fmp", "stooq"}
                else "yfinance"
            ),
            disabled=not openbb_enabled,
        )
    with col_obb_2:
        ob_api_key = ""
        if openbb_enabled and openbb_provider != "yfinance":
            ob_api_key = st.text_input(
                f"{openbb_provider.upper()} API Key",
                value=str(openbb_keys.get(openbb_provider, "")),
                type="password",
            )
        cache_ttl = st.number_input(
            "缓存 TTL (秒)",
            min_value=60,
            max_value=3600,
            value=int(openbb_cfg.get("cache_ttl_seconds", 300)),
            disabled=not openbb_enabled,
        )

    st.caption(
        "说明：默认使用 yfinance 作为 OpenBB provider。其他 provider 需要 API Key。"
    )

    col_test1, col_test2 = st.columns([1, 3])
    with col_test1:
        if st.button("🧪 测试 OpenBB 连接", type="primary"):
            with st.spinner("正在获取 SPY 行情..."):
                try:
                    from libs.data_services_domain.openbb_adapter import OpenBBAdapter

                    adapter = OpenBBAdapter()
                    data = adapter.get_historical_price(
                        symbol="SPY", start_date="2026-02-01"
                    )
                    if data:
                        latest = data[-1]
                        st.success(
                            f"✅ OpenBB 连接正常！SPY 最新价: ${latest.get('close', 'N/A')}"
                        )
                    else:
                        st.warning("⚠️ 返回数据为空")
                except Exception as e:
                    st.error(f"❌ 测试失败: {e}")

with tab2:
    st.subheader("TradingAgents API 配置")

    ta_enabled = st.toggle(
        "启用 TradingAgents",
        value=ta_cfg.get("enabled", True),
        help="通过本地或 API 调用 TradingAgents 分析服务",
    )

    ta_mode = "本地导入 (Python)"
    ta_api_url = ""
    ta_api_key = ""
    ta_llm_provider = str(ta_cfg.get("llm_provider", "openai"))
    ta_timeout = int(ta_cfg.get("timeout_seconds", 240))
    ta_model_hint = str(ta_cfg.get("model_hint", ""))

    if ta_enabled:
        ta_mode = st.radio(
            "调用模式",
            ["本地导入 (Python)", "HTTP API"],
            index=0 if ta_cfg.get("mode", "local") == "local" else 1,
            horizontal=True,
        )

        if ta_mode == "HTTP API":
            col_api1, col_api2 = st.columns(2)
            with col_api1:
                ta_api_url = st.text_input(
                    "API Base URL",
                    value=ta_cfg.get("api_url", "http://localhost:8000"),
                    placeholder="https://api.tradingagents.example.com",
                )
            with col_api2:
                ta_api_key = st.text_input(
                    "API Key",
                    type="password",
                    value=ta_cfg.get("api_key", ""),
                    placeholder="sk-...",
                )

        st.markdown("**LLM Provider 配置**")
        col_ta1, col_ta2, col_ta3 = st.columns(3)
        with col_ta1:
            ta_llm_provider = st.selectbox(
                "llm_provider",
                ["openai", "anthropic", "google", "xai", "deepseek"],
                index=["openai", "anthropic", "google", "xai", "deepseek"].index(
                    str(ta_cfg.get("llm_provider", "openai"))
                    if str(ta_cfg.get("llm_provider", "openai"))
                    in {"openai", "anthropic", "google", "xai", "deepseek"}
                    else "openai"
                ),
            )
        with col_ta2:
            ta_timeout = st.number_input(
                "超时（秒）",
                min_value=30,
                max_value=900,
                value=int(ta_cfg.get("timeout_seconds", 240)),
            )
        with col_ta3:
            ta_model_hint = st.text_input(
                "模型提示（可选）",
                value=str(ta_cfg.get("model_hint", "")),
            )

        installed = bool(importlib.util.find_spec("tradingagents"))
        st.metric("安装状态", "已安装 ✅" if installed else "未安装 ❌")

        col_test_ta1, col_test_ta2 = st.columns([1, 3])
        with col_test_ta1:
            if st.button("🧪 测试 TradingAgents", type="primary"):
                with st.spinner("测试中..."):
                    try:
                        from libs.tradingagents_adapter.analyzer import (
                            TradingAgentsAnalyzer,
                        )

                        analyzer = TradingAgentsAnalyzer(llm_provider=ta_llm_provider)
                        result = analyzer.analyze(ticker="AAPL", date="2026-03-04")
                        st.success(
                            f"✅ 测试成功！决策: {result.decision}, 置信度: {result.confidence:.2%}"
                        )
                    except Exception as e:
                        st.error(f"❌ 测试失败: {e}")

with tab3:
    st.subheader("FRED 经济数据配置")

    fred_enabled = st.toggle(
        "启用 FRED 数据源",
        value=fred_cfg.get("enabled", False),
        help="美联储经济数据 (利率、就业、通胀等)",
    )

    fred_api_key_input = ""
    selected_series: list[str] = []

    if fred_enabled:
        fred_api_key_input = st.text_input(
            "FRED API Key",
            type="password",
            value=fred_cfg.get("api_key", ""),
            help="从 https://fred.stlouisfed.org/docs/api/api_key.html 申请",
        )

        available_series = {
            "DGS10": "10年期国债收益率",
            "DGS2": "2年期国债收益率",
            "T10Y2Y": "期限利差 (10Y-2Y)",
            "UNRATE": "失业率",
            "CPIAUCSL": "CPI (消费者价格指数)",
            "VIXCLS": "VIX波动率指数",
        }
        selected_series = st.multiselect(
            "关注指标",
            list(available_series.keys()),
            default=fred_cfg.get("series", ["DGS10"]),
            format_func=lambda x: f"{x} - {available_series[x]}",
        )

        col_test_f1, col_test_f2 = st.columns([1, 3])
        with col_test_f1:
            if st.button("🧪 测试 FRED", type="primary"):
                with st.spinner("正在获取 DGS10..."):
                    try:
                        from libs.data_services_domain.openbb_adapter import (
                            OpenBBAdapter,
                        )

                        adapter = OpenBBAdapter()
                        data = adapter.get_fred_series(series_id="DGS10")
                        if data:
                            latest = data[-1]
                            st.success(
                                f"✅ FRED 连接正常！10年期国债: {latest.get('value', 'N/A')}%"
                            )
                        else:
                            st.warning("⚠️ 返回数据为空")
                    except Exception as e:
                        st.error(f"❌ 测试失败: {e}")

with tab4:
    st.subheader("成本统计")
    cost_stats = ta_cfg.get(
        "cost_stats", {"today_usd": 0.0, "month_usd": 0.0, "total_requests": 0}
    )

    col_cs1, col_cs2, col_cs3 = st.columns(3)
    with col_cs1:
        st.metric("今日花费", f"${cost_stats.get('today_usd', 0):.2f}")
    with col_cs2:
        st.metric("本月花费", f"${cost_stats.get('month_usd', 0):.2f}")
    with col_cs3:
        st.metric("总请求数", cost_stats.get("total_requests", 0))

st.markdown("---")

if st.button("💾 保存所有配置", type="primary", use_container_width=True):
    new_config = dict(config)

    if "api_services" not in new_config:
        new_config["api_services"] = {}

    new_config["api_services"]["openbb"] = {
        "enabled": bool(openbb_enabled),
        "provider": str(openbb_provider),
        "cache_ttl_seconds": int(cache_ttl),
        "api_keys": {openbb_provider: str(ob_api_key)} if ob_api_key else {},
    }

    mode_val = "local" if ta_mode == "本地导入 (Python)" else "api"
    new_config["api_services"]["tradingagents"] = {
        "enabled": bool(ta_enabled),
        "mode": mode_val,
        "llm_provider": str(ta_llm_provider),
        "timeout_seconds": int(ta_timeout),
        "model_hint": str(ta_model_hint).strip(),
    }
    if mode_val == "api":
        new_config["api_services"]["tradingagents"]["api_url"] = ta_api_url
        new_config["api_services"]["tradingagents"]["api_key"] = ta_api_key

    new_config["api_services"]["fred"] = {
        "enabled": fred_enabled,
        "api_key": fred_api_key_input if fred_enabled else "",
        "series": selected_series if fred_enabled else [],
    }

    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(new_config, f, allow_unicode=True, default_flow_style=False)

    if fred_enabled and fred_api_key_input.strip():
        os.environ["FRED_API_KEY"] = fred_api_key_input.strip()

    st.success(f"✅ 配置已写入：{config_path}")

with st.expander("📋 当前配置预览"):
    st.json(
        {
            "openbb": {
                "enabled": openbb_enabled,
                "provider": openbb_provider,
            },
            "tradingagents": {
                "enabled": ta_enabled,
                "mode": ta_mode if ta_enabled else "local",
                "llm_provider": ta_llm_provider if ta_enabled else "-",
            },
            "fred": {
                "enabled": fred_enabled,
                "series_count": len(selected_series) if fred_enabled else 0,
            },
        }
    )
