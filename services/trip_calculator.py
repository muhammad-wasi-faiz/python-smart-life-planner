"""Trip cost calculation engine for Pakistan Trip Planner."""

from collections import namedtuple

from models.destination import Destination
from utils.calculations import (
    ACCOMMODATION_MULTIPLIERS,
    EMERGENCY_ALLOWANCE_RATE,
    TRANSPORT_MULTIPLIERS,
    TRAVEL_CATEGORY_MULTIPLIERS,
    calculate_required_rooms,
    round_pkr,
)
from utils.validators import (
    MAX_TRAVELLERS,
    VALID_ACCOMMODATION_OPTIONS,
    VALID_TRANSPORT_OPTIONS,
    VALID_TRAVEL_CATEGORIES,
    validate_choice,
    validate_positive_amount,
    validate_positive_int,
    validate_trip_duration,
)

TripCostBreakdown = namedtuple(
    "TripCostBreakdown",
    [
        "transportation_cost_per_person",
        "transportation_cost",
        "required_rooms",
        "room_cost_per_night",
        "accommodation_cost",
        "food_cost_per_person_day",
        "food_cost",
        "activities_cost",
        "misc_cost",
        "subtotal_cost",
        "emergency_allowance_rate",
        "emergency_allowance",
        "total_cost",
        "cost_per_person",
        "available_budget",
        "remaining_budget",
        "shortage",
    ],
)


class TripCostCalculator:
    """Calculates detailed PKR trip cost breakdowns from destination data and preferences."""

    def __init__(self, emergency_rate: float = EMERGENCY_ALLOWANCE_RATE) -> None:
        if emergency_rate < 0 or emergency_rate > 1:
            raise ValueError("Emergency allowance rate must be between 0 and 1.")
        self._emergency_rate = float(emergency_rate)

    @property
    def emergency_rate(self) -> float:
        return self._emergency_rate

    def calculate(
        self,
        destination: Destination,
        available_budget: float,
        travellers: int,
        days: int,
        nights: int,
        travel_category: str = "Standard",
        transport_preference: str = "Bus",
        accommodation_preference: str = "Standard Hotel",
    ) -> TripCostBreakdown:
        """Compute full trip expenses, emergency buffer, per-person cost, and budget balance."""
        budget = validate_positive_amount(available_budget, "Available budget")
        num_travellers = validate_positive_int(
            travellers, field_name="Travellers", min_value=1, max_value=MAX_TRAVELLERS
        )
        num_days, num_nights = validate_trip_duration(days, nights)

        category = validate_choice(travel_category, VALID_TRAVEL_CATEGORIES, "Travel category")
        transport = validate_choice(
            transport_preference, VALID_TRANSPORT_OPTIONS, "Transportation preference"
        )
        accommodation = validate_choice(
            accommodation_preference, VALID_ACCOMMODATION_OPTIONS, "Accommodation preference"
        )

        if category not in destination.supported_travel_categories:
            raise ValueError(
                f"{destination.name} does not support travel category '{category}'."
            )
        if transport not in destination.supported_transport_options:
            raise ValueError(
                f"{destination.name} does not support transportation '{transport}'. "
                f"Supported: {', '.join(destination.supported_transport_options)}."
            )
        if num_nights > 0 and accommodation not in destination.supported_accommodation_options:
            raise ValueError(
                f"{destination.name} does not support accommodation '{accommodation}'. "
                f"Supported: {', '.join(destination.supported_accommodation_options)}."
            )

        cat_mult = TRAVEL_CATEGORY_MULTIPLIERS[category]
        trans_mult = TRANSPORT_MULTIPLIERS[transport]
        accom_mult = ACCOMMODATION_MULTIPLIERS[accommodation]

        transport_per_person = round_pkr(
            destination.transport_cost_per_person * cat_mult * trans_mult
        )
        transportation_cost = round_pkr(transport_per_person * num_travellers)

        if num_nights == 0:
            required_rooms = 0
            room_cost_per_night = 0.0
            accommodation_cost = 0.0
        else:
            required_rooms = calculate_required_rooms(num_travellers, destination.room_capacity)
            room_cost_per_night = round_pkr(
                destination.accommodation_cost_per_room_night * cat_mult * accom_mult
            )
            accommodation_cost = round_pkr(room_cost_per_night * required_rooms * num_nights)

        food_per_person_day = round_pkr(destination.food_cost_per_person_day * cat_mult)
        food_cost = round_pkr(food_per_person_day * num_travellers * num_days)

        activities_cost = round_pkr(
            destination.activities_cost_per_person * num_travellers * cat_mult
        )
        misc_cost = round_pkr(destination.misc_cost * cat_mult)

        subtotal_cost = round_pkr(
            transportation_cost + accommodation_cost + food_cost + activities_cost + misc_cost
        )
        emergency_allowance = round_pkr(subtotal_cost * self._emergency_rate)
        total_cost = round_pkr(subtotal_cost + emergency_allowance)
        cost_per_person = round_pkr(total_cost / num_travellers)
        remaining_budget = round_pkr(budget - total_cost)
        shortage = round_pkr(max(0.0, total_cost - budget))

        return TripCostBreakdown(
            transportation_cost_per_person=transport_per_person,
            transportation_cost=transportation_cost,
            required_rooms=required_rooms,
            room_cost_per_night=room_cost_per_night,
            accommodation_cost=accommodation_cost,
            food_cost_per_person_day=food_per_person_day,
            food_cost=food_cost,
            activities_cost=activities_cost,
            misc_cost=misc_cost,
            subtotal_cost=subtotal_cost,
            emergency_allowance_rate=self._emergency_rate,
            emergency_allowance=emergency_allowance,
            total_cost=total_cost,
            cost_per_person=cost_per_person,
            available_budget=budget,
            remaining_budget=remaining_budget,
            shortage=shortage,
        )
