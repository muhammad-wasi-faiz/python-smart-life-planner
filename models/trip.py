"""TripPlan domain model encapsulating trip parameters, costs, and itinerary."""

import copy

from models.base import BaseRecord
from utils.validators import (
    MAX_TRAVELLERS,
    VALID_ACCOMMODATION_OPTIONS,
    VALID_DESTINATION_TYPES,
    VALID_TRANSPORT_OPTIONS,
    VALID_TRAVEL_CATEGORIES,
    validate_choice,
    validate_non_empty_text,
    validate_positive_amount,
    validate_positive_int,
    validate_trip_duration,
)


class TripPlan(BaseRecord):
    """Represents a planned Pakistan trip with calculated expenses and confirmation state."""

    def __init__(
        self,
        available_budget: float,
        travellers: int,
        destination_name: str,
        departure_city: str,
        days: int,
        nights: int,
        travel_category: str = "Standard",
        transport_preference: str = "Bus",
        accommodation_preference: str = "Standard Hotel",
        destination_type: str = "Any",
        cost_breakdown: dict | None = None,
        feasibility_status: str = "",
        itinerary: list[dict] | None = None,
        record_id: str | None = None,
        created_at: str | None = None,
        confirmed: bool = False,
    ) -> None:
        super().__init__(
            record_id=record_id,
            created_at=created_at,
            confirmed=confirmed,
            prefix="TRIP",
        )
        self._available_budget = validate_positive_amount(available_budget, "Available budget")
        self._travellers = validate_positive_int(
            travellers, field_name="Travellers", min_value=1, max_value=MAX_TRAVELLERS
        )
        self._destination_name = validate_non_empty_text(destination_name, "Destination")
        self._departure_city = validate_non_empty_text(departure_city, "Departure city")
        self._days, self._nights = validate_trip_duration(days, nights)
        self._travel_category = validate_choice(
            travel_category, VALID_TRAVEL_CATEGORIES, "Travel category"
        )
        self._transport_preference = validate_choice(
            transport_preference, VALID_TRANSPORT_OPTIONS, "Transportation preference"
        )
        self._accommodation_preference = validate_choice(
            accommodation_preference, VALID_ACCOMMODATION_OPTIONS, "Accommodation preference"
        )
        self._destination_type = validate_choice(
            destination_type, VALID_DESTINATION_TYPES, "Destination type"
        )
        self._cost_breakdown = dict(cost_breakdown or {})
        self._feasibility_status = feasibility_status
        self._itinerary = list(itinerary or [])

    @property
    def trip_id(self) -> str:
        return self._record_id

    @property
    def available_budget(self) -> float:
        return self._available_budget

    @property
    def travellers(self) -> int:
        return self._travellers

    @property
    def destination_name(self) -> str:
        return self._destination_name

    @property
    def departure_city(self) -> str:
        return self._departure_city

    @property
    def days(self) -> int:
        return self._days

    @property
    def nights(self) -> int:
        return self._nights

    @property
    def travel_category(self) -> str:
        return self._travel_category

    @property
    def transport_preference(self) -> str:
        return self._transport_preference

    @property
    def accommodation_preference(self) -> str:
        return self._accommodation_preference

    @property
    def destination_type(self) -> str:
        return self._destination_type

    @property
    def cost_breakdown(self) -> dict:
        return dict(self._cost_breakdown)

    @property
    def feasibility_status(self) -> str:
        return self._feasibility_status

    @property
    def itinerary(self) -> list[dict]:
        return list(self._itinerary)

    def update_evaluation(
        self,
        cost_breakdown: dict,
        feasibility_status: str,
        itinerary: list[dict],
    ) -> None:
        """Store recalculated breakdown, feasibility classification, and itinerary."""
        self._cost_breakdown = dict(cost_breakdown)
        self._feasibility_status = feasibility_status
        self._itinerary = list(itinerary)

    def clone(self) -> "TripPlan":
        """Create a deep copy of this TripPlan for safe draft modifications."""
        return copy.deepcopy(self)

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "trip_id": self._record_id,
                "available_budget": self._available_budget,
                "travellers": self._travellers,
                "destination_name": self._destination_name,
                "departure_city": self._departure_city,
                "days": self._days,
                "nights": self._nights,
                "travel_category": self._travel_category,
                "transport_preference": self._transport_preference,
                "accommodation_preference": self._accommodation_preference,
                "destination_type": self._destination_type,
                "cost_breakdown": dict(self._cost_breakdown),
                "feasibility_status": self._feasibility_status,
                "itinerary": list(self._itinerary),
            }
        )
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "TripPlan":
        """Reconstruct a TripPlan from persisted dictionary data."""
        if not isinstance(data, dict):
            raise ValueError("Trip record must be a dictionary.")
        return cls(
            available_budget=data["available_budget"],
            travellers=data["travellers"],
            destination_name=data["destination_name"],
            departure_city=data["departure_city"],
            days=data["days"],
            nights=data["nights"],
            travel_category=data.get("travel_category", "Standard"),
            transport_preference=data.get("transport_preference", "Bus"),
            accommodation_preference=data.get("accommodation_preference", "Standard Hotel"),
            destination_type=data.get("destination_type", "Any"),
            cost_breakdown=data.get("cost_breakdown"),
            feasibility_status=data.get("feasibility_status", ""),
            itinerary=data.get("itinerary"),
            record_id=data.get("trip_id") or data.get("record_id"),
            created_at=data.get("created_at"),
            confirmed=data.get("confirmed", False),
        )
