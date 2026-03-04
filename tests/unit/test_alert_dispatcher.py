from __future__ import annotations

from libs.alerts import AlertChannels, AlertDispatcher


def test_trade_alert_only_over_threshold() -> None:
    dispatcher = AlertDispatcher()
    no_event = dispatcher.send_trade_alert(amount_usd=9000, threshold_usd=10000)
    assert no_event is None

    event = dispatcher.send_trade_alert(amount_usd=15000, threshold_usd=10000)
    assert event is not None
    assert "大额交易" in event.title


def test_loss_alert_only_over_threshold() -> None:
    dispatcher = AlertDispatcher()
    no_event = dispatcher.send_loss_alert(daily_loss_pct=1.2, threshold_pct=2.0)
    assert no_event is None

    event = dispatcher.send_loss_alert(daily_loss_pct=2.5, threshold_pct=2.0)
    assert event is not None
    assert "单日亏损" in event.title


def test_channel_status_reflects_config() -> None:
    dispatcher = AlertDispatcher(
        channels=AlertChannels(in_app=True, email_enabled=True, webhook_enabled=False)
    )
    status = dispatcher.channel_status()
    assert status["in_app"] is True
    assert status["email"] is True
    assert status["webhook"] is False


def test_set_channels_updates_runtime_status() -> None:
    dispatcher = AlertDispatcher(
        channels=AlertChannels(in_app=True, email_enabled=False, webhook_enabled=False)
    )
    dispatcher.set_channels(
        AlertChannels(in_app=True, email_enabled=True, webhook_enabled=True)
    )
    status = dispatcher.channel_status()
    assert status["email"] is True
    assert status["webhook"] is True
