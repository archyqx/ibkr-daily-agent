"""TCA 引擎单元测试。"""

from datetime import datetime, timezone
from uuid import uuid4

from services.tca_engine.engine import TCAEngine


def test_compute_slippage_bps_positive():
    engine = TCAEngine()
    slippage = engine.compute_slippage_bps(fill_price=101.0, signal_price=100.0)
    assert slippage == 100.0


def test_compute_slippage_bps_negative():
    engine = TCAEngine()
    slippage = engine.compute_slippage_bps(fill_price=99.0, signal_price=100.0)
    assert slippage == -100.0


def test_compute_slippage_bps_zero():
    engine = TCAEngine()
    slippage = engine.compute_slippage_bps(fill_price=100.0, signal_price=100.0)
    assert slippage == 0.0


def test_record_execution():
    engine = TCAEngine()
    now = datetime.now(timezone.utc)

    metrics = engine.record_execution(
        order_intent_id=uuid4(),
        signal_time=now,
        signal_price=100.0,
        fill_time=now,
        fill_price=101.0,
        quantity=10.0,
        side="buy",
    )

    assert metrics.slippage_bps == 100.0
    assert metrics.benchmark_type == "mid"
