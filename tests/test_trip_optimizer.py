"""Tests for dynamic TripOptimizer recommendations and boundary handling."""

from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import TripOptimizer
from services.trip_planner import TripPlanner


def test_optimizer_finds_strictly_feasible_alternatives_for_hunza_over_budget(trip_planner: TripPlanner):
    # Skardu/Hunza for 4 pax, 5D/4N with budget 90000 is over budget, while Murree/Swat/Lahore or fewer pax fit.
    evaluation = trip_planner.create_trip_plan(
        available_budget=90000,
        travellers=4,
        destination_name="Hunza",
        departure_city="Islamabad",
        days=4,
        nights=3,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Standard Hotel",
        destination_type="Any",
    )
    assert evaluation["feasibility"]["is_feasible"] is False

    report = trip_planner.get_optimization_report()
    assert report["is_over_budget"] is True
    assert report["budget_increase"]["additional_budget_needed"] == evaluation["breakdown"].shortage
    assert report["ranked_alternatives"], "Expected at least one feasible alternative."

    for alt in report["ranked_alternatives"]:
        assert alt.total_cost <= 90000
        assert alt.remaining_budget >= 0

    scores = [alt.score for alt in report["ranked_alternatives"]]
    assert scores == sorted(scores, reverse=True)


def test_optimizer_reduce_travellers_and_duration_accuracy(trip_planner: TripPlanner):
    # Pick a budget where 3 pax in Murree is over budget, 1-2 pax or shorter duration is affordable
    murree = trip_planner.get_destination("Murree")
    calc = TripCostCalculator()
    one_pax_cost = calc.calculate(murree, 100000, travellers=1, days=3, nights=2).total_cost
    three_pax_cost = calc.calculate(murree, 100000, travellers=3, days=3, nights=2).total_cost
    budget = round((one_pax_cost + three_pax_cost) / 2, 2)

    params = {
        "available_budget": budget,
        "travellers": 3,
        "days": 3,
        "nights": 2,
        "travel_category": "Standard",
        "transport_preference": "Bus",
        "accommodation_preference": "Standard Hotel",
        "destination_type": "Mountains",
    }
    optimizer = TripOptimizer(calc)
    breakdown = calc.calculate(murree, **{k: v for k, v in params.items() if k != "destination_type"})
    res = optimizer.optimize(trip_planner.destinations, murree, params, breakdown)

    if res["reduce_travellers"] is not None:
        assert res["reduce_travellers"].travellers < 3
        assert res["reduce_travellers"].total_cost <= budget
    if res["reduce_duration"] is not None:
        assert res["reduce_duration"].days <= 3
        assert res["reduce_duration"].total_cost <= budget


def test_optimizer_handles_budget_insufficient_for_one_traveller_and_no_match(trip_planner: TripPlanner):
    evaluation = trip_planner.create_trip_plan(
        available_budget=1500,
        travellers=2,
        destination_name="Skardu",
        departure_city="Lahore",
        days=2,
        nights=1,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Standard Hotel",
        destination_type="Lakes & Nature",
    )
    assert evaluation["feasibility"]["is_feasible"] is False

    report = trip_planner.get_optimization_report()
    assert report["reduce_travellers"] is None
    assert report["reduce_duration"] is None
    assert report["alternative_destinations"] == []
    assert report["adjusted_preferences"] == []
    assert report["ranked_alternatives"] == []
    assert "No destination or adjustment fits" in report["summary_message"]

