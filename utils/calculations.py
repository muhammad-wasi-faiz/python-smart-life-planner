"""Reusable financial calculation and currency formatting helpers."""

import math

EMERGENCY_ALLOWANCE_RATE = 0.10

TRAVEL_CATEGORY_MULTIPLIERS = {
    "Budget": 0.85,
    "Standard": 1.00,
    "Premium": 1.45,
}

TRANSPORT_MULTIPLIERS = {
    "Bus": 1.00,
    "Train": 1.10,
    "Private Car": 1.35,
    "Flight": 2.20,
}

ACCOMMODATION_MULTIPLIERS = {
    "Guest House": 0.85,
    "Standard Hotel": 1.00,
    "Resort": 1.50,
}


def round_pkr(amount: float) -> float:
    """Round a PKR monetary amount consistently to two decimal places."""
    return round(float(amount), 2)


def format_pkr(amount: float) -> str:
    """Format a numeric value as Pakistani Rupees (PKR)."""
    value = round_pkr(amount)
    if value < 0:
        return f"-PKR {abs(value):,.2f}"
    return f"PKR {value:,.2f}"


def calculate_required_rooms(travellers: int, room_capacity: int) -> int:
    """Compute ceiling(travellers / room_capacity) with positive input checks."""
    if travellers < 1:
        raise ValueError("Travellers must be at least 1.")
    if room_capacity < 1:
        raise ValueError("Room capacity must be at least 1.")
    return math.ceil(travellers / room_capacity)


def calculate_percentage(part: float, total: float) -> float:
    """Calculate percentage safely, returning 0.0 when total is non-positive."""
    if total <= 0:
        return 0.0
    return round((part / total) * 100.0, 2)
