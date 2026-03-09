"""Odds 引擎单元测试。"""

import uuid

from services.odds_engine.engine import OddsEngine


def test_odds_engine_neutral_default():
    engine = OddsEngine()
    event_id = uuid.uuid4()
    evidence_ids = [uuid.uuid4()]

    odds = engine.compute(event_id, evidence_ids)

    assert odds.event_id == event_id
    assert odds.direction == "neutral"
    assert odds.confidence == 0.5
    assert odds.horizon == "1w"


def test_odds_engine_bullish_tag():
    engine = OddsEngine()
    event_id = uuid.uuid4()
    evidence_ids = [uuid.uuid4()]

    odds = engine.compute(event_id, evidence_ids, tags=["bullish"])

    assert odds.direction == "up"
    assert odds.p_up > odds.p_down
    assert odds.confidence == 0.6


def test_odds_engine_bearish_tag():
    engine = OddsEngine()
    event_id = uuid.uuid4()
    evidence_ids = [uuid.uuid4()]

    odds = engine.compute(event_id, evidence_ids, tags=["bearish"])

    assert odds.direction == "down"
    assert odds.p_down > odds.p_up
    assert odds.confidence == 0.6
