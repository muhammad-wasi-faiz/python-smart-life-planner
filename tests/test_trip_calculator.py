"""Unit and boundary tests for TripCostCalculator and Destination validation."""

import math

import pytest

from models.destination import Destination
from services.trip_calculator import TripCostCalculator
from utils.validators import MAX_TRAVELLERS, MAX_TRIP_DAYS


def test_standard_trip_cost_calculation(sample_destination: Destination):
    calculator = TripCostCalculator(emergency_rate=0.10)
    # 4 travellers, capacity 3 -> ceil(4/3) = 2 rooms
    breakdown = calculator.calculate(
        destination=sample_destination,
        available_budget=100000,
        travellers=4,
        days=3,
        nights=2,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Standard Hotel",
    )

    assert breakdown.required_rooms == 2
    assert breakdown.transportation_cost == 3500 * 4
    assert breakdown.accommodation_cost == 7500 * 2 * 2
    assert breakdown.food_cost == 2200 * 4 * 3
    assert breakdown.activities_cost == 1800 * 4
    assert breakdown.misc_cost == 1500
    expected_subtotal = 14000 + 30000 + 26400 + 7200 + 1500
    assert breakdown.subtotal_cost == expected_subtotal
    assert breakdown.emergency_allowance == round(expected_subtotal * 0.10, 2)
    expected_total = round(expected_subtotal * 1.10, 2)
    assert breakdown.total_cost == expected_total
    assert breakdown.cost_per_person == round(expected_total / 4, 2)
    assert breakdown.remaining_budget == round(100000 - expected_total, 2)
    assert breakdown.shortage == 0.0


@pytest.mark.parametrize("travellers,capacity,expected_rooms", [(1, 2, 1), (2, 2, 1), (3, 2, 2), (5, 3, 2), (7, 3, 3)])
def test_multiple_rooms_calculated_from_room_capacity(travellers, capacity, expected_rooms):
    dest = Destination(
        name="TestSpot",
        region="North",
        category="Mountains",
        transport_cost_per_person=2000,
        accommodation_cost_per_room_night=5000,
        food_cost_per_person_day=1000,
        activities_cost_per_person=500,
        misc_cost=500,
        room_capacity=capacity,
    )
    calc = TripCostCalculator()
    breakdown = calc.calculate(dest, available_budget=200000, travellers=travellers, days=2, nights=1)
    assert breakdown.required_rooms == math.ceil(travellers / capacity)
    assert breakdown.required_rooms == expected_rooms
    assert breakdown.accommodation_cost == 5000 * expected_rooms * 1


def test_zero_night_trip_has_zero_accommodation_cost(sample_destination: Destination):
    calc = TripCostCalculator()
    breakdown = calc.calculate(
        destination=sample_destination,
        available_budget=50000,
        travellers=3,
        days=1,
        nights=0,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Resort",
    )
    assert breakdown.required_rooms == 0
    assert breakdown.room_cost_per_night == 0.0
    assert breakdown.accommodation_cost == 0.0
    assert breakdown.food_cost == 2200 * 3 * 1


def test_max_travellers_and_max_days_boundary(sample_destination: Destination):
    calc = TripCostCalculator()
    breakdown = calc.calculate(
        destination=sample_destination,
        available_budget=10000000,
        travellers=MAX_TRAVELLERS,
        days=MAX_TRIP_DAYS,
        nights=MAX_TRIP_DAYS,
    )
    assert breakdown.required_rooms == math.ceil(MAX_TRAVELLERS / sample_destination.room_capacity)
    assert breakdown.total_cost > 0

    with pytest.raises(ValueError):
        calc.calculate(
            destination=sample_destination,
            available_budget=10000000,
            travellers=MAX_TRAVELLERS + 1,
            days=2,
            nights=1,
        )


def test_unsupported_transport_preference_raises_value_error(sample_destination: Destination):
    calc = TripCostCalculator()
    with pytest.raises(ValueError, match="does not support transportation"):
        calc.calculate(
            destination=sample_destination,
            available_budget=80000,
            travellers=2,
            days=2,
            nights=1,
            transport_preference="Flight",
        )


def test_invalid_or_missing_destination_cost_information_rejected():
    with pytest.raises(ValueError):
        Destination.from_dict({"name": "Broken", "region": "Nowhere", "category": "Mountains"})
    with pytest.raises(ValueError):
        Destination(
            name="BadCost",
            region="North",
            category="Mountains",
            transport_cost_per_person=-100,
            accommodation_cost_per_room_night=5000,
            food_cost_per_person_day=1500,
            activities_cost_per_person=500,
            misc_cost=200,
            room_capacity=2,
        )

