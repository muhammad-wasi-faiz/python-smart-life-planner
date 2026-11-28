"""Tests for TripFeasibilityChecker classification and financial boundaries."""

import pytest

from models.destination import Destination
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator


def test_exact_budget_and_pkr_one_boundaries(sample_destination: Destination):
    calc = TripCostCalculator()
    checker = TripFeasibilityChecker()

    probe = calc.calculate(
        destination=sample_destination,
        available_budget=100000,
        travellers=2,
        days=2,
        nights=1,
    )
    exact_total = probe.total_cost

    exact_bd = calc.calculate(sample_destination, available_budget=exact_total, travellers=2, days=2, nights=1)
    exact_res = checker.evaluate(exact_bd)
    assert exact_res["status"] == TripFeasibilityChecker.STATUS_EXACTLY_WITHIN_BUDGET
    assert exact_res["is_feasible"] is True
    assert exact_res["remaining_budget"] == 0.0
    assert exact_res["shortage"] == 0.0

    below_bd = calc.calculate(sample_destination, available_budget=exact_total - 1, travellers=2, days=2, nights=1)
    below_res = checker.evaluate(below_bd)
    assert below_res["status"] == TripFeasibilityChecker.STATUS_OVER_BUDGET
    assert below_res["is_feasible"] is False
    assert below_res["shortage"] == 1.0

    above_bd = calc.calculate(sample_destination, available_budget=exact_total + 1, travellers=2, days=2, nights=1)
    above_res = checker.evaluate(above_bd)
    assert above_res["status"] == TripFeasibilityChecker.STATUS_WITHIN_BUDGET
    assert above_res["is_feasible"] is True
    assert above_res["remaining_budget"] == 1.0


def test_emergency_allowance_makes_affordable_subtotal_unaffordable(sample_destination: Destination):
    calc = TripCostCalculator(emergency_rate=0.10)
    checker = TripFeasibilityChecker()

    probe = calc.calculate(sample_destination, available_budget=100000, travellers=2, days=2, nights=1)
    # Choose budget strictly between subtotal and total_cost
    borderline_budget = probe.subtotal_cost + 100.0
    assert probe.subtotal_cost <= borderline_budget < probe.total_cost

    bd = calc.calculate(sample_destination, available_budget=borderline_budget, travellers=2, days=2, nights=1)
    res = checker.evaluate(bd)

    assert res["status"] == TripFeasibilityChecker.STATUS_OVER_BUDGET
    assert res["is_feasible"] is False
    assert res["emergency_triggered_shortage"] is True
    assert any("emergency allowance" in note.lower() for note in res["explanation_notes"])

