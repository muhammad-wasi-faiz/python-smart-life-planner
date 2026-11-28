"""Destination domain model for Pakistan Trip Planner."""

from utils.validators import (
    VALID_ACCOMMODATION_OPTIONS,
    VALID_DESTINATION_TYPES,
    VALID_TRANSPORT_OPTIONS,
    VALID_TRAVEL_CATEGORIES,
    validate_choice,
    validate_non_empty_text,
    validate_non_negative_amount,
    validate_positive_amount,
    validate_positive_int,
)

_ALLOWED_DEST_CATEGORIES = tuple(c for c in VALID_DESTINATION_TYPES if c != "Any")


class Destination:
    """Represents a travel destination in Pakistan with base cost estimates."""

    def __init__(
        self,
        name: str,
        region: str,
        category: str,
        transport_cost_per_person: float,
        accommodation_cost_per_room_night: float,
        food_cost_per_person_day: float,
        activities_cost_per_person: float,
        misc_cost: float,
        room_capacity: int,
        supported_travel_categories: list[str] | tuple[str, ...] | None = None,
        supported_transport_options: list[str] | tuple[str, ...] | None = None,
        supported_accommodation_options: list[str] | tuple[str, ...] | None = None,
        highlights: list[str] | None = None,
    ) -> None:
        self._name = validate_non_empty_text(name, "Destination name")
        self._region = validate_non_empty_text(region, "Region")
        self._category = validate_choice(
            category, _ALLOWED_DEST_CATEGORIES, field_name="Destination category"
        )
        self._transport_cost_per_person = validate_positive_amount(
            transport_cost_per_person, "Transport cost per person"
        )
        self._accommodation_cost_per_room_night = validate_non_negative_amount(
            accommodation_cost_per_room_night, "Accommodation cost per room/night"
        )
        self._food_cost_per_person_day = validate_positive_amount(
            food_cost_per_person_day, "Food cost per person/day"
        )
        self._activities_cost_per_person = validate_non_negative_amount(
            activities_cost_per_person, "Activities cost per person"
        )
        self._misc_cost = validate_non_negative_amount(misc_cost, "Miscellaneous cost")
        self._room_capacity = validate_positive_int(
            room_capacity, field_name="Room capacity", min_value=1, max_value=10
        )

        raw_cats = supported_travel_categories or list(VALID_TRAVEL_CATEGORIES)
        self._supported_travel_categories = tuple(
            validate_choice(c, VALID_TRAVEL_CATEGORIES, "Travel category") for c in raw_cats
        )
        raw_transports = supported_transport_options or ["Bus", "Private Car"]
        self._supported_transport_options = tuple(
            validate_choice(t, VALID_TRANSPORT_OPTIONS, "Transport option") for t in raw_transports
        )
        raw_accom = supported_accommodation_options or list(VALID_ACCOMMODATION_OPTIONS)
        self._supported_accommodation_options = tuple(
            validate_choice(a, VALID_ACCOMMODATION_OPTIONS, "Accommodation option")
            for a in raw_accom
        )
        self._highlights = tuple(str(h).strip() for h in (highlights or []) if str(h).strip())

    @property
    def name(self) -> str:
        return self._name

    @property
    def region(self) -> str:
        return self._region

    @property
    def category(self) -> str:
        return self._category

    @property
    def transport_cost_per_person(self) -> float:
        return self._transport_cost_per_person

    @property
    def accommodation_cost_per_room_night(self) -> float:
        return self._accommodation_cost_per_room_night

    @property
    def food_cost_per_person_day(self) -> float:
        return self._food_cost_per_person_day

    @property
    def activities_cost_per_person(self) -> float:
        return self._activities_cost_per_person

    @property
    def misc_cost(self) -> float:
        return self._misc_cost

    @property
    def room_capacity(self) -> int:
        return self._room_capacity

    @property
    def supported_travel_categories(self) -> tuple[str, ...]:
        return self._supported_travel_categories

    @property
    def supported_transport_options(self) -> tuple[str, ...]:
        return self._supported_transport_options

    @property
    def supported_accommodation_options(self) -> tuple[str, ...]:
        return self._supported_accommodation_options

    @property
    def highlights(self) -> tuple[str, ...]:
        return self._highlights

    @classmethod
    def from_dict(cls, data: dict) -> "Destination":
        """Build a Destination instance from JSON dictionary data."""
        if not isinstance(data, dict):
            raise ValueError("Destination record must be a dictionary.")
        required_keys = (
            "name",
            "region",
            "category",
            "transport_cost_per_person",
            "accommodation_cost_per_room_night",
            "food_cost_per_person_day",
            "room_capacity",
        )
        missing = [key for key in required_keys if key not in data]
        if missing:
            raise ValueError(f"Destination record missing required fields: {', '.join(missing)}")

        return cls(
            name=data["name"],
            region=data["region"],
            category=data["category"],
            transport_cost_per_person=data["transport_cost_per_person"],
            accommodation_cost_per_room_night=data["accommodation_cost_per_room_night"],
            food_cost_per_person_day=data["food_cost_per_person_day"],
            activities_cost_per_person=data.get("activities_cost_per_person", 0.0),
            misc_cost=data.get("misc_cost", 0.0),
            room_capacity=data["room_capacity"],
            supported_travel_categories=data.get("supported_travel_categories"),
            supported_transport_options=data.get("supported_transport_options"),
            supported_accommodation_options=data.get("supported_accommodation_options"),
            highlights=data.get("highlights"),
        )

    def to_dict(self) -> dict:
        """Serialize Destination to a dictionary."""
        return {
            "name": self._name,
            "region": self._region,
            "category": self._category,
            "transport_cost_per_person": self._transport_cost_per_person,
            "accommodation_cost_per_room_night": self._accommodation_cost_per_room_night,
            "food_cost_per_person_day": self._food_cost_per_person_day,
            "activities_cost_per_person": self._activities_cost_per_person,
            "misc_cost": self._misc_cost,
            "room_capacity": self._room_capacity,
            "supported_travel_categories": list(self._supported_travel_categories),
            "supported_transport_options": list(self._supported_transport_options),
            "supported_accommodation_options": list(self._supported_accommodation_options),
            "highlights": list(self._highlights),
        }

    def __repr__(self) -> str:
        return f"Destination(name={self._name!r}, region={self._region!r}, category={self._category!r})"
