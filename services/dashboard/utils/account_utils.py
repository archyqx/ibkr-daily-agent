"""Dashboard 账户数据统一获取工具。

所有页面应使用此模块获取账户数据，避免硬编码假数据。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

SESSION_KEY_ACCOUNT = "global_selected_account"


def load_account_config() -> dict[str, Any]:
    """加载账户配置文件。

    Returns:
        配置字典，如果文件不存在则返回空字典
    """
    config_path = Path("configs/account_dna.yaml")
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def get_linked_accounts(config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """获取已绑定的账户列表。

    Args:
        config: 配置字典，如果为 None 则自动加载

    Returns:
        账户信息列表，每个元素包含 id, type, active 等字段
    """
    if config is None:
        config = load_account_config()

    account_section = config.get("account", {})
    linked_accounts = account_section.get("linked_accounts", [])

    return linked_accounts


def get_account_ids(config: dict[str, Any] | None = None) -> list[str]:
    """获取所有账户 ID 列表。

    Args:
        config: 配置字典，如果为 None 则自动加载

    Returns:
        账户 ID 列表
    """
    if config is None:
        config = load_account_config()

    account_ids = []

    linked = get_linked_accounts(config)
    for acc in linked:
        acc_id = acc.get("id")
        if acc_id and acc_id not in account_ids:
            account_ids.append(acc_id)

    if not account_ids:
        account_section = config.get("account", {})
        primary_id = account_section.get("id")
        if primary_id:
            account_ids.append(primary_id)

    return account_ids


def get_active_account_id(config: dict[str, Any] | None = None) -> str | None:
    """获取当前激活的账户 ID。

    Args:
        config: 配置字典，如果为 None 则自动加载

    Returns:
        激活账户 ID，如果未配置则返回 None
    """
    if config is None:
        config = load_account_config()

    account_section = config.get("account", {})

    linked = account_section.get("linked_accounts", [])
    for acc in linked:
        if acc.get("active"):
            return acc.get("id")

    return account_section.get("id")


def get_account_info(
    account_id: str, config: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """获取指定账户的详细信息。

    Args:
        account_id: 账户 ID
        config: 配置字典，如果为 None 则自动加载

    Returns:
        账户信息字典，如果未找到则返回 None
    """
    if config is None:
        config = load_account_config()

    linked = get_linked_accounts(config)
    for acc in linked:
        if acc.get("id") == account_id:
            return acc

    return None


def is_paper_account(account_id: str) -> bool:
    """判断是否为模拟账户。

    Args:
        account_id: 账户 ID

    Returns:
        是否为模拟账户
    """
    if not account_id:
        return False

    account_lower = account_id.lower()

    if account_id.upper().startswith(("D", "DU")):
        return True

    if any(kw in account_lower for kw in ["paper", "sim", "test"]):
        return True

    return False


def get_account_type(account_id: str, config: dict[str, Any] | None = None) -> str:
    """获取账户类型。

    Args:
        account_id: 账户 ID
        config: 配置字典，如果为 None 则自动加载

    Returns:
        账户类型: "paper", "real", "temporary", "unknown"
    """
    if config is None:
        config = load_account_config()

    account_info = get_account_info(account_id, config)
    if account_info:
        acc_type = account_info.get("type")
        if acc_type:
            return acc_type

    if is_paper_account(account_id):
        return "paper"

    return "unknown"


def get_account_display_label(account_id: str, config: dict[str, Any] | None = None) -> str:
    """获取账户的显示标签。

    Args:
        account_id: 账户 ID
        config: 配置字典，如果为 None 则自动加载

    Returns:
        显示标签，如 "paper-001 🧪" 或 "U1234567 💰"
    """
    if not account_id:
        return "未配置"

    acc_type = get_account_type(account_id, config)

    if acc_type == "paper":
        return f"{account_id} 🧪"
    elif acc_type == "real":
        return f"{account_id} 💰"
    elif acc_type == "temporary":
        return f"{account_id} 🔧"
    else:
        return account_id


def get_global_selected_account() -> str | None:
    """获取全局选中的账户 ID（从 session_state）。

    Returns:
        当前选中的账户 ID
    """
    import streamlit as st

    return st.session_state.get(SESSION_KEY_ACCOUNT)


def set_global_selected_account(account_id: str) -> None:
    """设置全局选中的账户 ID（写入 session_state）。

    Args:
        account_id: 要设置的账户 ID
    """
    import streamlit as st

    st.session_state[SESSION_KEY_ACCOUNT] = account_id


def init_global_account() -> str | None:
    """初始化全局账户（如果未设置则使用激活账户）。

    Returns:
        当前账户 ID
    """
    import streamlit as st

    if SESSION_KEY_ACCOUNT not in st.session_state:
        active_id = get_active_account_id()
        if active_id:
            st.session_state[SESSION_KEY_ACCOUNT] = active_id

    return st.session_state.get(SESSION_KEY_ACCOUNT)


def is_real_account_global() -> bool:
    """判断当前全局账户是否为真实账户。

    Returns:
        是否为真实账户
    """
    account_id = get_global_selected_account()
    if not account_id:
        return False
    return get_account_type(account_id) == "real"


def render_global_account_selector() -> str | None:
    """渲染全局账户选择器组件。

    应在页面顶部调用此函数。

    Returns:
        当前选中的账户 ID
    """
    import streamlit as st

    init_global_account()

    account_ids = get_account_ids()
    current = get_global_selected_account()

    if not account_ids:
        st.warning("⚠️ 尚未配置账户，请先在「账户配置」页面添加账户")
        return None

    default_index = 0
    if current and current in account_ids:
        default_index = account_ids.index(current)
    elif get_active_account_id() in account_ids:
        default_index = account_ids.index(get_active_account_id())

    col1, col2, col3 = st.columns([1.5, 2, 2])

    with col1:
        selected = st.selectbox(
            "📁 账户",
            account_ids,
            index=default_index,
            key="global_account_selector",
            help="切换账户（全局同步）",
        )

        if selected:
            set_global_selected_account(selected)

    with col2:
        if selected:
            st.caption(f"当前: {get_account_display_label(selected)}")

    with col3:
        acc_type = get_account_type(selected) if selected else "unknown"
        if acc_type == "real":
            st.error("⚠️ 真实账户 - 谨慎操作")
        elif acc_type == "paper":
            st.info("🧪 模拟账户")

    return selected


def render_real_account_watermark_if_needed() -> None:
    """如果是真实账户，渲染全屏水印。"""
    import streamlit as st

    if not is_real_account_global():
        return

    account_id = get_global_selected_account()
    css_html = f"""
    <style>
    .live-watermark {{
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%) rotate(-45deg);
        font-size: 120px;
        color: rgba(255, 0, 0, 0.1);
        font-weight: bold;
        z-index: 9999;
        pointer-events: none;
        white-space: nowrap;
    }}
    </style>
    <div class="live-watermark">🔴 LIVE</div>
    """
    st.markdown(css_html, unsafe_allow_html=True)
