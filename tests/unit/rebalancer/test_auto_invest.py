from __future__ import annotations

from datetime import date

from libs.rebalancer.auto_invest import AutoInvestPlanner, InvestFrequency, InvestStatus


def test_create_plan_and_list() -> None:
    planner = AutoInvestPlanner(use_db=False)
    _ = planner.create_plan(
        name="weekly-qqqm",
        symbol="QQQM",
        amount_usd=1000,
        frequency=InvestFrequency.WEEKLY,
        start_date=date(2026, 3, 2),
    )

    plans = planner.list_plans()
    assert len(plans) == 1
    assert plans[0].symbol == "QQQM"
    assert plans[0].amount_usd == 1000


def test_weekly_should_execute() -> None:
    planner = AutoInvestPlanner(use_db=False)
    plan = planner.create_plan(
        name="weekly-spy",
        symbol="SPY",
        amount_usd=500,
        frequency=InvestFrequency.WEEKLY,
        start_date=date(2026, 3, 2),
    )

    assert plan.should_execute_today(date(2026, 3, 9)) is True
    assert plan.should_execute_today(date(2026, 3, 10)) is False


def test_record_execution_updates_stats() -> None:
    planner = AutoInvestPlanner(use_db=False)
    plan = planner.create_plan(
        name="daily-sgov",
        symbol="SGOV",
        amount_usd=200,
        frequency=InvestFrequency.DAILY,
        start_date=date(2026, 3, 1),
        max_executions=1,
    )

    execution = planner.record_execution(
        plan.plan_id, executed_shares=2.0, executed_price=100.0
    )
    assert execution is not None

    updated = planner.get_plan(plan.plan_id)
    assert updated is not None
    assert updated.executed_count == 1
    assert updated.total_invested == 200.0
    assert updated.status == InvestStatus.COMPLETED


def test_monthly_next_execution_handles_short_month() -> None:
    planner = AutoInvestPlanner(use_db=False)
    plan = planner.create_plan(
        name="monthly-edge",
        symbol="QQQM",
        amount_usd=300,
        frequency=InvestFrequency.MONTHLY,
        start_date=date(2026, 1, 31),
    )

    next_date = plan.get_next_execution_date(date(2026, 1, 31))
    assert next_date == date(2026, 2, 28)
