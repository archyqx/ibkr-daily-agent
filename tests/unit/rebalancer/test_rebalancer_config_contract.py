"""调仓配置契约测试。"""

from typing import cast

import yaml


def test_rebalancer_config_contract():
    with open("configs/rebalancer.yaml", "r", encoding="utf-8") as f:
        cfg = cast(dict[str, object], yaml.safe_load(f))
    rebalance_cfg = cast(dict[str, object], cfg["rebalance"])
    fx_cfg = cast(dict[str, object], cfg["fx"])
    weights_cfg = cast(dict[str, object], cfg["weights"])
    risk_on = cast(dict[str, object], weights_cfg["risk_on"])
    assert rebalance_cfg["threshold"] == 0.08
    assert fx_cfg["usdcny_low"] == 6.9
    assert fx_cfg["usdcny_high"] == 7.4
    assert set(risk_on.keys()) == {"qqq_etf", "spy_etf", "cash_etf"}


def test_symbols_section_exists():
    with open("configs/rebalancer.yaml", "r", encoding="utf-8") as f:
        cfg = cast(dict[str, object], yaml.safe_load(f))
    symbols = cast(dict[str, object], cfg["symbols"])
    assert symbols["qqq_etf"] == "QQQM"
    assert symbols["spy_etf"] == "SPY"
    assert symbols["cash_etf"] == "SGOV"


def test_fx_commission_config():
    with open("configs/rebalancer.yaml", "r", encoding="utf-8") as f:
        cfg = cast(dict[str, object], yaml.safe_load(f))
    fx_cfg = cast(dict[str, object], cfg["fx"])
    assert fx_cfg["commission_rate"] == 0.001
    assert fx_cfg["commission_fixed"] == 2.0
