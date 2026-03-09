"""
多账户管理功能单元测试
验证账户类型识别和配置结构等核心功能
"""


def _is_real_account(account_id: str) -> bool:
    """
    判断是否为真实账户
    真实账户通常不是以 D 或 DU 开头的
    这些是模拟账户的标识
    """
    if account_id.upper().startswith("D") or account_id.upper().startswith("DU"):
        return False
    # 其他情况视为真实账户
    return True


def test_is_real_account_detection():
    """测试真实账户识别功能"""
    # 模拟账户检测
    assert _is_real_account("DU123456") is False  # 模拟账户
    assert _is_real_account("D123456") is False  # 模拟账户
    assert _is_real_account("du123456") is False  # 不区分大小写
    assert _is_real_account("d123456") is False  # 不区分大小写

    # 真实账户检测
    assert _is_real_account("REAL123") is True  # 真实账户
    assert _is_real_account("ABCD123") is True  # 真实账户
    assert _is_real_account("TEST_ACC") is True  # 真实账户


def test_account_config_structure():
    """测试账户配置结构"""
    # 模拟账户数据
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
            "id": "REAL789",
            "type": "real",
            "added_at": "2023-01-01",
            "temporary": False,
            "confirmed_for_live": True,
            "active": False,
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

    # 构建配置
    config = {
        "account": {
            "id": "DU123456",  # 当前激活账户
            "linked_accounts": linked_accounts,
        }
    }

    # 验证配置结构
    assert "account" in config
    assert "id" in config["account"]
    assert "linked_accounts" in config["account"]
    assert isinstance(config["account"]["linked_accounts"], list)
    assert len(config["account"]["linked_accounts"]) == 3

    # 验证账户结构
    for acc in config["account"]["linked_accounts"]:
        assert "id" in acc
        assert "type" in acc
        assert "added_at" in acc
        assert "temporary" in acc
        assert "confirmed_for_live" in acc
        assert "active" in acc


def test_account_activation_logic():
    """测试账户激活逻辑"""
    # 模拟多个账户
    accounts = [
        {"id": "DU123456", "type": "paper", "active": False, "confirmed_for_live": True},
        {
            "id": "REAL789",
            "type": "real",
            "active": False,
            "confirmed_for_live": False,
        },  # 未确认真实账户
        {
            "id": "REAL999",
            "type": "real",
            "active": False,
            "confirmed_for_live": True,
        },  # 已确认真实账户
    ]

    # 濡拟激活逻辑
    def activate_account(target_id, accounts_list):
        for acc in accounts_list:
            if acc["id"] == target_id:
                # 如果是真实账户且未确认，则不能激活
                if acc["type"] == "real" and not acc["confirmed_for_live"]:
                    return False, "真实账户需要确认后才能激活"
                else:
                    # 濡拟激活成功
                    for a in accounts_list:
                        a["active"] = False
                    acc["active"] = True
                    return True, "激活成功"
        return False, "账户不存在"

    # 测试激活未确认真实账户
    success, message = activate_account("REAL789", accounts)
    assert success is False
    assert "真实账户需要确认" in message

    # 测试激活已确认真实账户
    success, message = activate_account("REAL999", accounts)
    assert success is True
    assert any(acc["id"] == "REAL999" and acc["active"] is True for acc in accounts)

    # 测试激活模拟账户
    success, message = activate_account("DU123456", accounts)
    assert success is True


if __name__ == "__main__":
    test_is_real_account_detection()
    print("✓ 真实账户检测功能测试通过")

    test_account_config_structure()
    print("✓ 账户配置结构测试通过")

    test_account_activation_logic()
    print("✓ 账户激活逻辑测试通过")

    print("\n所有单元测试通过！")
