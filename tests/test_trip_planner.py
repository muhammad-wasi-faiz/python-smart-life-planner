"""Tests for TripPlanner workflow, dynamic modifications, cancellation, and persistence."""

import pytest

from services.trip_planner import TripPlanner
from utils.data_manager import DataManager


def test_create_confirm_modify_and_cancel_preserves_confirmed_plan(trip_planner: TripPlanner):
    trip_planner.create_trip_plan(
        available_budget=120000,
        travellers=2,
        destination_name="Murree",
        departure_city="Lahore",
        days=3,
        nights=2,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Standard Hotel",
        destination_type="Mountains",
    )
    confirmed = trip_planner.confirm_draft()
    assert confirmed.is_confirmed is True
    original_total = confirmed.cost_breakdown["total_cost"]

    # Modify multiple parameters simultaneously in draft
    draft_eval = trip_planner.modify_draft(
        available_budget=250000,
        travellers=4,
        days=4,
        nights=3,
        destination_name="Hunza",
    )
    assert draft_eval["plan"].is_confirmed is False
    assert draft_eval["plan"].destination_name == "Hunza"
    assert draft_eval["breakdown"].total_cost != original_total

    # Cancel draft changes -> previous confirmed plan remains intact
    restored = trip_planner.cancel_draft()
    assert restored is not None
    assert restored.destination_name == "Murree"
    assert restored.travellers == 2
    assert restored.cost_breakdown["total_cost"] == original_total
    assert trip_planner.draft_plan is None


def test_repeated_budget_changes_and_confirmed_persistence(isolated_env: DataManager):
    planner = TripPlanner(data_manager=isolated_env)
    planner.create_trip_plan(
        available_budget=25000,
        travellers=2,
        destination_name="Lahore",
        departure_city="Islamabad",
        days=2,
        nights=1,
    )
    ev1 = planner.modify_draft(available_budget=15000)
    assert ev1["feasibility"]["is_feasible"] is False

    ev2 = planner.modify_draft(available_budget=80000)
    assert ev2["feasibility"]["is_feasible"] is True
    confirmed = planner.confirm_draft()

    # Reload in a fresh TripPlanner instance to verify JSON persistence
    reloaded = TripPlanner(data_manager=isolated_env)
    assert len(reloaded.confirmed_trips) == 1
    assert reloaded.confirmed_trips[0].trip_id == confirmed.trip_id
    assert reloaded.confirmed_trips[0].available_budget == 80000.0


def test_destination_change_after_recommendations_and_zero_night_itinerary(trip_planner: TripPlanner):
    ev = trip_planner.create_trip_plan(
        available_budget=40000,
        travellers=2,
        destination_name="Skardu",
        departure_city="Islamabad",
        days=3,
        nights=2,
        destination_type="Lakes & Nature",
    )
    assert ev["feasibility"]["is_feasible"] is False
    opt = trip_planner.get_optimization_report()
    if opt["ranked_alternatives"]:
        applied = trip_planner.apply_alternative(opt["ranked_alternatives"][0])
        assert applied["feasibility"]["is_feasible"] is True

    # Zero-night day trip itinerary check
    day_trip = trip_planner.create_trip_plan(
        available_budget=30000,
        travellers=2,
        destination_name="Islamabad",
        departure_city="Rawalpindi",
        days=1,
        nights=0,
    )
    assert day_trip["breakdown"].accommodation_cost == 0.0
    assert len(day_trip["plan"].itinerary) == 1
    assert "Zero-Night" in day_trip["plan"].itinerary[0]["stay"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"destination_name": "Atlantis"},
        {"days": 2, "nights": 3},
        {"days": 0, "nights": 0},
        {"travellers": 0},
        {"available_budget": -500},
    ],
)
def test_invalid_trip_inputs_raise_value_error(trip_planner: TripPlanner, kwargs: dict):
    base = {
        "available_budget": 50000,
        "travellers": 2,
        "destination_name": "Murree",
        "departure_city": "Islamabad",
        "days": 2,
        "nights": 1,
    }
    base.update(kwargs)
    with pytest.raises(ValueError):
        trip_planner.create_trip_plan(**base)


def test_cli_menu_handles_invalid_option_and_unconfirmed_exit(isolated_env: DataManager):
    from main import SmartLifePlanner

    # Pre-confirm a trip first
    planner = TripPlanner(data_manager=isolated_env)
    planner.create_trip_plan(100000, 2, "Murree", "Islamabad", 2, 1)
    confirmed = planner.confirm_draft()

    # Simulate CLI: invalid main menu -> Trip Planner -> Load Trip -> Modify Budget -> Cancel/Exit without confirm -> Exit
    inputs = iter(["99", "1", "5", "1", "2", "1", "50000", "8", "7", "5"])
    outputs: list[str] = []
    app = SmartLifePlanner(
        base_dir=isolated_env.base_dir,
        input_fn=lambda _: next(inputs),
        output_fn=outputs.append,
    )
    app.run()

    transcript = "\n".join(outputs)
    assert "Invalid menu option" in transcript
    assert app.trip_planner.confirmed_trips[0].available_budget == confirmed.available_budget

