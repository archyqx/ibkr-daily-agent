"""执行引擎单元测试。"""

from services.execution_engine.engine import ExecutionEngine, PlaybookConfig


def test_check_execution_gate_passes():
    engine = ExecutionEngine()
    allowed, reason = engine.check_execution_gate(
        confidence=0.7,
        risk_pass=True,
        evidence_tiers=["A"],
        playbook_name="trend_follow",
    )
    assert allowed is True
    assert reason == "passed"


def test_check_execution_gate_low_confidence():
    engine = ExecutionEngine()
    allowed, reason = engine.check_execution_gate(
        confidence=0.4,
        risk_pass=True,
        evidence_tiers=["A"],
        playbook_name="trend_follow",
    )
    assert allowed is False
    assert "confidence" in reason.lower()


def test_check_execution_gate_risk_blocked():
    engine = ExecutionEngine()
    allowed, reason = engine.check_execution_gate(
        confidence=0.7,
        risk_pass=False,
        evidence_tiers=["A"],
        playbook_name="trend_follow",
    )
    assert allowed is False
    assert "risk" in reason.lower()


def test_check_execution_gate_evidence_tier():
    engine = ExecutionEngine()
    allowed, reason = engine.check_execution_gate(
        confidence=0.7,
        risk_pass=True,
        evidence_tiers=["B", "C"],
        playbook_name="trend_follow",
    )
    assert allowed is False
    assert "evidence" in reason.lower()


def test_check_execution_gate_unknown_playbook():
    engine = ExecutionEngine()
    allowed, reason = engine.check_execution_gate(
        confidence=0.7,
        risk_pass=True,
        evidence_tiers=["A"],
        playbook_name="unknown",
    )
    assert allowed is False
    assert "not found" in reason


def test_generate_order_intent():
    engine = ExecutionEngine()
    intent = engine.generate_order_intent(
        account_id="paper-001",
        symbol="QQQ",
        side="buy",
        quantity=10,
        playbook_name="trend_follow",
    )
    assert intent.account_id == "paper-001"
    assert intent.symbol == "QQQ"
    assert intent.side == "buy"
    assert intent.quantity == 10
    assert intent.status == "proposed"
    assert intent.strategy_tag == "trend_follow"


def test_auto_playbook_allowed():
    engine = ExecutionEngine()
    allowed, _ = engine.check_execution_gate(
        confidence=0.6,
        risk_pass=True,
        evidence_tiers=["S"],
        playbook_name="cash_parking",
    )
    assert allowed is True
