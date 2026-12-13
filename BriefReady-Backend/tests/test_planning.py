"""Unit tests for deterministic planning calculations and missing-rate handling."""

from app.planning_schemas import (
    CostRange,
    DurationRange,
    EffortRange,
    Milestone,
    PlanTask,
    RateConfig,
)
from app.planning_service import calculate_cost_range, recalculate_plan_totals


def test_missing_rate_returns_not_calculated():
    effort = EffortRange(minHours=6, maxHours=10)
    cost = calculate_cost_range(effort, RateConfig(rate=None, unit="hourly", currency="USD"))
    assert cost.minCost is None
    assert cost.maxCost is None
    assert cost.note == "Not calculated — add your rate to estimate cost."


def test_hourly_rate_cost_calculation():
    effort = EffortRange(minHours=6, maxHours=10)
    cost = calculate_cost_range(effort, RateConfig(rate=50, unit="hourly", currency="EUR"))
    assert cost.minCost == 300.0
    assert cost.maxCost == 500.0
    assert cost.currency == "EUR"
    assert cost.rateBasis == "EUR 50/hourly"


def test_recalculate_plan_totals_consistency():
    t1 = PlanTask(
        id="t1",
        title="Setup auth",
        description="Implement login",
        effort=EffortRange(minHours=6, maxHours=12),
        duration=DurationRange(minDays=1, maxDays=2),
        cost=CostRange(),
    )
    t2 = PlanTask(
        id="t2",
        title="Build dashboard",
        description="Create UI",
        effort=EffortRange(minHours=12, maxHours=18),
        duration=DurationRange(minDays=2, maxDays=3),
        cost=CostRange(),
    )
    ms = Milestone(
        id="m1",
        title="Core",
        purpose="Core features",
        description="Build core",
        order=1,
        tasks=[t1, t2],
        effort=EffortRange(minHours=0, maxHours=0),
        duration=DurationRange(minDays=0, maxDays=0),
        cost=CostRange(),
    )
    rate_cfg = RateConfig(rate=100, unit="hourly", currency="USD")
    updated, total_effort, total_duration, total_cost = recalculate_plan_totals([ms], rate_cfg)

    assert total_effort.minHours == 18.0
    assert total_effort.maxHours == 30.0
    assert total_cost.minCost == 1800.0
    assert total_cost.maxCost == 3000.0
    assert updated[0].effort.minHours == 18.0
    assert total_duration.minDays == 3.0
    assert total_duration.maxDays == 5.0
