"""IBKR 适配器单元测试。"""

import pytest

from libs.broker.base import BrokerAdapter
from libs.broker.ibkr_adapter import (
    IBKRAdapter,
    IBKRConnectionError,
    IBKRError,
    IBKROrderError,
    IBKRValidationError,
)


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


def test_ibkr_adapter_has_cancel_order_method():
    """IBKRAdapter 有 cancel_order 方法。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert hasattr(adapter, "cancel_order")


def test_ibkr_adapter_has_get_order_status_method():
    """IBKRAdapter 有 get_order_status 方法。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert hasattr(adapter, "get_order_status")


def test_ibkr_adapter_has_auto_reconnect_params():
    """IBKRAdapter 支持自动重连参数。"""
    adapter = IBKRAdapter(
        host="127.0.0.1",
        port=4002,
        client_id=7,
        auto_reconnect=True,
        max_reconnect_attempts=5,
        reconnect_delay=2.0,
    )
    assert adapter._auto_reconnect is True
    assert adapter._max_reconnect_attempts == 5
    assert adapter._reconnect_delay == 2.0


def test_ibkr_error_inheritance():
    """异常类继承关系正确。"""
    assert issubclass(IBKRConnectionError, IBKRError)
    assert issubclass(IBKROrderError, IBKRError)
    assert issubclass(IBKRValidationError, IBKRError)


def test_ibkr_connection_error_raises():
    """IBKRConnectionError 可以被抛出和捕获。"""
    with pytest.raises(IBKRConnectionError):
        raise IBKRConnectionError("连接失败")


def test_ibkr_order_error_raises():
    """IBKROrderError 可以被抛出和捕获。"""
    with pytest.raises(IBKROrderError):
        raise IBKROrderError("订单错误")


def test_cancel_order_not_connected_raises():
    """未连接时调用 cancel_order 抛出 RuntimeError。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    with pytest.raises(RuntimeError, match="未连接到"):
        adapter.cancel_order("12345")


def test_get_order_status_not_connected_raises():
    """未连接时调用 get_order_status 抛出 RuntimeError。"""
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    with pytest.raises(RuntimeError, match="未连接到"):
        adapter.get_order_status("12345")
