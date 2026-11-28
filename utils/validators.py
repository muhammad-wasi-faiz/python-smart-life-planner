"""Input validation functions and domain boundaries for Smart Life Planner."""

from datetime import datetime
import math
import re
from typing import Iterable

MAX_TRAVELLERS = 50
MAX_TRIP_DAYS = 30

VALID_TRAVEL_CATEGORIES = ("Budget", "Standard", "Premium")
VALID_DESTINATION_TYPES = ("Mountains", "Historical Places", "Lakes & Nature", "Any")
VALID_TRANSPORT_OPTIONS = ("Bus", "Train", "Private Car", "Flight")
VALID_ACCOMMODATION_OPTIONS = ("Guest House", "Standard Hotel", "Resort")
VALID_BUDGET_TYPES = ("Home & Kitchen", "Personal Finance")

_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _parse_number(value, field_name: str) -> float:
    """Convert numeric input to a finite float, rejecting booleans and empty strings."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field_name} must be a valid number.")
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{field_name} cannot be empty.")
        value = stripped
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid numeric value.") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be a finite number.")
    return numeric


def validate_positive_amount(value, field_name: str = "Amount") -> float:
    """Validate that an amount is strictly greater than zero."""
    numeric = _parse_number(value, field_name)
    if numeric <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return round(numeric, 2)


def validate_non_negative_amount(value, field_name: str = "Amount") -> float:
    """Validate that an amount is zero or positive."""
    numeric = _parse_number(value, field_name)
    if numeric < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return round(numeric, 2)


def validate_positive_int(
    value,
    field_name: str = "Value",
    min_value: int = 1,
    max_value: int | None = None,
) -> int:
    """Validate an integer within inclusive bounds."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field_name} must be a whole number.")
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{field_name} cannot be empty.")
        if not re.fullmatch(r"[+-]?\d+", stripped):
            raise ValueError(f"{field_name} must be a whole integer.")
        parsed = int(stripped)
    elif isinstance(value, int):
        parsed = value
    else:
        raise ValueError(f"{field_name} must be a whole integer.")

    if parsed < min_value:
        raise ValueError(f"{field_name} must be at least {min_value}.")
    if max_value is not None and parsed > max_value:
        raise ValueError(f"{field_name} cannot exceed {max_value}.")
    return parsed


def validate_trip_duration(days, nights) -> tuple[int, int]:
    """Validate trip days and nights independently, enforcing 0 <= nights <= days."""
    valid_days = validate_positive_int(
        days,
        field_name="Trip days",
        min_value=1,
        max_value=MAX_TRIP_DAYS,
    )
    valid_nights = validate_positive_int(
        nights,
        field_name="Trip nights",
        min_value=0,
        max_value=MAX_TRIP_DAYS,
    )
    if valid_nights > valid_days:
        raise ValueError("Number of nights cannot exceed the number of days.")
    return valid_days, valid_nights


def validate_non_empty_text(value, field_name: str = "Input") -> str:
    """Validate that a text input is a non-empty string."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    return cleaned


def validate_choice(
    value,
    valid_choices: Iterable[str],
    field_name: str = "Option",
    case_insensitive: bool = True,
) -> str:
    """Validate that a selection matches one of the allowed options."""
    cleaned = validate_non_empty_text(value, field_name=field_name)
    choices_list = list(valid_choices)
    if case_insensitive:
        lookup = {choice.lower(): choice for choice in choices_list}
        matched = lookup.get(cleaned.lower())
        if matched is not None:
            return matched
    elif cleaned in choices_list:
        return cleaned

    options_str = ", ".join(choices_list)
    raise ValueError(f"Invalid {field_name}: '{cleaned}'. Allowed options: {options_str}.")


def validate_email(email: str) -> str:
    """Validate an email address format."""
    cleaned = validate_non_empty_text(email, field_name="Email")
    if not _EMAIL_PATTERN.fullmatch(cleaned):
        raise ValueError(f"Invalid email address format: '{cleaned}'.")
    return cleaned


def validate_date_string(date_str: str, field_name: str = "Date") -> str:
    """Validate a date string in YYYY-MM-DD format."""
    cleaned = validate_non_empty_text(date_str, field_name=field_name)
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format (e.g., 2026-11-28).") from exc
    return parsed.strftime("%Y-%m-%d")


def validate_budget_month(month_str: str) -> str:
    """Validate a budget month label (YYYY-MM or Month YYYY)."""
    cleaned = validate_non_empty_text(month_str, field_name="Budget month")
    if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", cleaned):
        return cleaned
    for fmt in ("%B %Y", "%b %Y"):
        try:
            datetime.strptime(cleaned, fmt)
            return cleaned
        except ValueError:
            continue
    raise ValueError("Budget month must be in YYYY-MM (e.g., 2026-11) or 'Month YYYY' format.")


def validate_developer_config(config: dict) -> dict:
    """Validate developer metadata loaded from config/developer.json."""
    if not isinstance(config, dict):
        raise ValueError("Developer configuration must be a JSON object.")
    name = validate_non_empty_text(config.get("developer_name"), field_name="developer_name")
    username = validate_non_empty_text(config.get("github_username"), field_name="github_username")
    email = validate_email(config.get("email", ""))
    return {
        "developer_name": name,
        "github_username": username,
        "email": email,
    }
