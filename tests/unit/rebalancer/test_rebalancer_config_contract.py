"""调仓配置契约测试。"""

import yaml


def test_rebalancer_config_contract():
    """配置文件包含所有必需字段。"""
    with open("configs/rebalancer.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    assert cfg["rebalance"]["threshold"] == 0.08
    assert cfg["fx"]["usdcny_low"] == 6.9
    assert cfg["fx"]["usdcny_high"] == 7.4
    assert set(cfg["weights"]["risk_on"].keys()) == {"QQQ", "SPY", "SGOV"}
