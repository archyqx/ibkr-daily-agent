"""IBKR 适配器单元测试。"""

from libs.broker.base import BrokerAdapter
from libs.broker.ibkr_adapter import IBKRAdapter


def test_ibkr_adapter_conforms_protocol():
    """IBKRAdapter 满足 BrokerAdapter Protocol。"""
    adapter: BrokerAdapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert adapter is not None


def test_ibkr_adapter_has_margin_precheck():
    """IBKRAdapter 有保证金预检方法。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert hasattr(adapter, "precheck_margin")


def test_precheck_margin_passes():
    """可用资金足够时通过。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert adapter.precheck_margin(10000, 12000, buffer=0.05) is True


def test_precheck_margin_fails():
    """可用资金不足时拒绝。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert adapter.precheck_margin(10000, 10000, buffer=0.05) is False
