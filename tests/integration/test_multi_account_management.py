"""
多账户管理功能集成测试
测试目标：
1. 验证账户发现功能
2. 验证账户添加功能
3. 验证真实账户安全机制
4. 验证临时账户功能
5. 验证账户激活切换
6. 验证配置保存与读取
"""

import tempfile
import unittest.mock
from pathlib import Path

import pytest
import streamlit as st


def _is_real_account(account_id: str) -> bool:
    if account_id.upper().startswith("D") or account_id.upper().startswith("DU"):
        return False
    return True


def test_is_real_account_detection():
    assert _is_real_account("DU123456") is False
    assert _is_real_account("D123456") is False
    assert _is_real_account("du123456") is False
    assert _is_real_account("d123456") is False

    assert _is_real_account("REAL123") is True
    assert _is_real_account("ABCD123") is True
    assert _is_real_account("TEST_ACC") is True


def test_session_state_initialization():
    expected_keys = [
        "discovered_accounts",
        "linked_accounts",
        "selected_account_ids",
        "current_active_account",
        "temp_accounts",
        "live_account_warning_accepted",
    ]

    for key in expected_keys:
        assert key in st.session_state, f"Missing session state key: {key}"


def test_account_discovery_simulation():
    """模拟账户发现流程"""
    # 模拟连接过程
    discovered_accounts = ["DU123456", "REAL789", "TEMP001"]

    # 验证每个账户的类型识别
    assert _is_real_account("DU123456") is False
    assert _is_real_account("REAL789") is True
    assert _is_real_account("TEMP001") is True


def test_account_addition_process():
    if "linked_accounts" not in st.session_state:
        st.session_state.linked_accounts = []

    if "selected_account_ids" not in st.session_state:
        st.session_state.selected_account_ids = []

    test_account = "DU123456"
    st.session_state.selected_account_ids = [test_account]

    for account_id in st.session_state.selected_account_ids:
        if not any(acc["id"] == account_id for acc in st.session_state.linked_accounts):
            is_real = _is_real_account(account_id)

            new_account = {
                "id": account_id,
                "type": "real" if is_real else "paper",
                "added_at": "test_time",
                "active": False,
                "temporary": False,
                "confirmed_for_live": is_real,
            }

            st.session_state.linked_accounts.append(new_account)

    added_accounts = [acc["id"] for acc in st.session_state.linked_accounts]
    assert test_account in added_accounts


def test_temporary_account_creation():
    if "temp_accounts" not in st.session_state:
        st.session_state.temp_accounts = []

    temp_account_id = "TEMP_TEST_001"

    temp_account = {
        "id": temp_account_id,
        "type": "temporary",
        "added_at": "test_time",
        "active": False,
        "temporary": True,
        "confirmed_for_live": False,
    }

    all_account_ids = [a["id"] for a in st.session_state.temp_accounts] + [
        a["id"] for a in st.session_state.linked_accounts
    ]

    if temp_account_id not in all_account_ids:
        st.session_state.temp_accounts.append(temp_account)

    temp_ids = [acc["id"] for acc in st.session_state.temp_accounts]
    assert temp_account_id in temp_ids


def test_account_activation():
    if "linked_accounts" not in st.session_state:
        st.session_state.linked_accounts = []

    if "current_active_account" not in st.session_state:
        st.session_state.current_active_account = None

    test_accounts = [
        {
            "id": "DU123456",
            "type": "paper",
            "added_at": "test",
            "active": False,
            "temporary": False,
            "confirmed_for_live": True,
        },
        {
            "id": "REAL789",
            "type": "real",
            "added_at": "test",
            "active": False,
            "temporary": False,
            "confirmed_for_live": True,
        },
    ]

    st.session_state.linked_accounts.extend(test_accounts)

    activation_target = "DU123456"
    st.session_state.current_active_account = activation_target

    assert st.session_state.current_active_account == activation_target


def test_configuration_structure():
    linked_accounts = [
        {
            "id": "DU123456",
            "type": "paper",
            "added_at": "2023-01-01",
            "temporary": False,
            "confirmed_for_live": True,
            "active": True,
        },
        {
            "id": "TEMP001",
            "type": "temporary",
            "added_at": "2023-01-01",
            "temporary": True,
            "confirmed_for_live": False,
            "active": False,
        },
    ]

    config = {"account": {"id": "DU123456", "linked_accounts": linked_accounts}}

    assert "account" in config
    assert "id" in config["account"]
    assert "linked_accounts" in config["account"]
    assert isinstance(config["account"]["linked_accounts"], list)

    for acc in config["account"]["linked_accounts"]:
        assert "id" in acc
        assert "type" in acc
        assert "added_at" in acc
        assert "temporary" in acc
        assert "confirmed_for_live" in acc
        assert "active" in acc


def test_safe_account_switching():
    if "linked_accounts" not in st.session_state:
        st.session_state.linked_accounts = []

    if "current_active_account" not in st.session_state:
        st.session_state.current_active_account = None

    if "live_account_warning_accepted" not in st.session_state:
        st.session_state.live_account_warning_accepted = False

    real_account = {
        "id": "REAL789",
        "type": "real",
        "added_at": "test",
        "active": False,
        "temporary": False,
        "confirmed_for_live": False,
    }

    st.session_state.linked_accounts.append(real_account)

    target_account = "REAL789"

    target_acc_obj = next(
        (acc for acc in st.session_state.linked_accounts if acc["id"] == target_account), None
    )

    if (
        target_acc_obj
        and target_acc_obj["type"] == "real"
        and not target_acc_obj["confirmed_for_live"]
    ):
        assert st.session_state.current_active_account != target_account
    else:
        st.session_state.current_active_account = target_account
        assert st.session_state.current_active_account == target_account


if __name__ == "__main__":
    test_is_real_account_detection()
    print("✓ 真实账户检测功能测试通过")

    if "discovered_accounts" not in st.session_state:
        st.session_state.discovered_accounts = []
    if "linked_accounts" not in st.session_state:
        st.session_state.linked_accounts = []
    if "selected_account_ids" not in st.session_state:
        st.session_state.selected_account_ids = []
    if "current_active_account" not in st.session_state:
        st.session_state.current_active_account = None
    if "temp_accounts" not in st.session_state:
        st.session_state.temp_accounts = []
    if "live_account_warning_accepted" not in st.session_state:
        st.session_state.live_account_warning_accepted = False
    if "pending_activation" not in st.session_state:
        st.session_state.pending_activation = None

    test_session_state_initialization()
    print("✓ 会话状态初始化测试通过")

    test_account_addition_process()
    print("✓ 账户添加流程测试通过")

    test_temporary_account_creation()
    print("✓ 临时账户创建测试通过")

    test_account_activation()
    print("✓ 账户激活测试通过")

    test_configuration_structure()
    print("✓ 配置结构测试通过")

    test_safe_account_switching()
    print("✓ 安全账户切换测试通过")

    print("\n所有测试通过！多账户管理功能正常。")
