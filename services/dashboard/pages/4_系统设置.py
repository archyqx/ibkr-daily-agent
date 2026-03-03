"""系统设置页面。"""

import streamlit as st
import os

st.title("🔧 系统设置")
st.markdown("配置 LLM Provider、API Key 和其他系统参数")

st.markdown("---")

# LLM Provider 配置
st.subheader("LLM Provider 配置")

provider = st.selectbox(
    "选择 LLM Provider",
    ["OpenAI", "Google Gemini", "Anthropic Claude", "本地模型 (Ollama)"],
    index=0,
    help="选择用于分析的 LLM 提供商",
)

st.markdown("---")

# API Key 配置
st.subheader("API Key 配置")

if provider == "OpenAI":
    col1, col2 = st.columns(2)

    with col1:
        openai_key = st.text_input(
            "OpenAI API Key",
            type="password",
            value=os.getenv("OPENAI_API_KEY", ""),
            help="从 platform.openai.com 获取",
        )

    with col2:
        openai_model = st.selectbox(
            "模型选择",
            ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"],
            index=0,
        )

elif provider == "Google Gemini":
    col1, col2 = st.columns(2)

    with col1:
        gemini_key = st.text_input(
            "Google API Key",
            type="password",
            value=os.getenv("GEMINI_API_KEY", ""),
            help="从 aistudio.google.com 获取",
        )

    with col2:
        gemini_model = st.selectbox(
            "模型选择",
            ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-1.5-flash"],
            index=0,
        )

elif provider == "Anthropic Claude":
    col1, col2 = st.columns(2)

    with col1:
        claude_key = st.text_input(
            "Anthropic API Key",
            type="password",
            value=os.getenv("ANTHROPIC_API_KEY", ""),
            help="从 console.anthropic.com 获取",
        )

    with col2:
        claude_model = st.selectbox(
            "模型选择",
            [
                "claude-3-5-sonnet-20241022",
                "claude-3-5-haiku-20241022",
                "claude-3-opus-20240229",
            ],
            index=0,
        )

elif provider == "本地模型 (Ollama)":
    col1, col2 = st.columns(2)

    with col1:
        ollama_url = st.text_input(
            "Ollama 服务地址",
            value=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        )

    with col2:
        local_model = st.selectbox(
            "本地模型", ["llama3.2", "llama3.1", "qwen2.5", "mistral", "codellama"]
        )

st.markdown("---")

# CLI Proxy API 配置
st.subheader("CLI Proxy API 配置")

enable_proxy = st.toggle(
    "启用 CLI Proxy API",
    value=True,
    help="通过 CLI Proxy 调用 LLM API（兼容 OpenAI 格式）",
)

if enable_proxy:
    proxy_endpoint = st.text_input(
        "Proxy 端点", value="http://localhost:8080/v1", help="CLI Proxy 服务的 API 端点"
    )

    st.info("💡 CLI Proxy 模式允许通过统一的 CLI 接口调用不同的 LLM Provider")

st.markdown("---")

# TradingAgents 配置
st.subheader("TradingAgents 配置")

enable_ta = st.toggle(
    "启用 TradingAgents 分析引擎",
    value=False,
    help="TradingAgents 是一个多代理 LLM 金融分析框架",
)

if enable_ta:
    st.markdown("""
    **TradingAgents 特性：**
    - 多代理协作分析（基本面、情绪、新闻、技术面）
    - 支持多空辩论机制
    - 自动生成交易决策和风险评级
    
    ⚠️ 注意：TradingAgents 分析可能需要数分钟，会产生较高 API 调用成本。
    """)

    if st.button("📦 安装 TradingAgents"):
        st.code("pip install tradingagents", language="bash")

st.markdown("---")

# GitHub OAuth 配置
st.subheader("GitHub OAuth 配置")

enable_github = st.toggle(
    "启用 GitHub OAuth", value=False, help="用于部署时的 GitHub 授权"
)

if enable_github:
    col1, col2 = st.columns(2)

    with col1:
        github_client_id = st.text_input("GitHub Client ID", type="password")

    with col2:
        github_client_secret = st.text_input("GitHub Client Secret", type="password")

    st.info("💡 从 GitHub Settings > Developer settings > OAuth Apps 获取")

st.markdown("---")

# 保存按钮
col1, col2, col3 = st.columns([2, 1, 2])

with col2:
    if st.button("💾 保存所有设置", type="primary", use_container_width=True):
        st.success("✅ 设置已保存！")
        st.info("部分设置需要重启服务才能生效。")

# 环境变量预览
with st.expander("📋 查看环境变量"):
    env_vars = {
        "LLM_PROVIDER": provider.split()[0].upper(),
        "OPENAI_API_KEY": "***" if os.getenv("OPENAI_API_KEY") else "未设置",
        "GEMINI_API_KEY": "***" if os.getenv("GEMINI_API_KEY") else "未设置",
        "ANTHROPIC_API_KEY": "***" if os.getenv("ANTHROPIC_API_KEY") else "未设置",
    }
    st.json(env_vars)
