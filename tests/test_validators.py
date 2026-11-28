"""Unit and boundary tests for input validators."""

import pytest

from utils.validators import (
    MAX_TRAVELLERS,
    MAX_TRIP_DAYS,
    VALID_TRAVEL_CATEGORIES,
    validate_budget_month,
    validate_choice,
    validate_date_string,
    validate_developer_config,
    validate_email,
    validate_non_negative_amount,
    validate_positive_amount,
    validate_positive_int,
    validate_trip_duration,
)


@pytest.mark.parametrize("bad_amount", ["", "   ", "abc", None, True, False, 0, -1, -500.5, float("nan"), float("inf")])
def test_validate_positive_amount_rejects_invalid_inputs(bad_amount):
    with pytest.raises(ValueError):
        validate_positive_amount(bad_amount, "Budget")


@pytest.mark.parametrize("good_amount,expected", [("5000", 5000.0), (1234.567, 1234.57), (1, 1.0)])
def test_validate_positive_amount_accepts_valid_inputs(good_amount, expected):
    assert validate_positive_amount(good_amount, "Budget") == expected


@pytest.mark.parametrize("bad_amount", ["", "xyz", None, True, -0.01, -100])
def test_validate_non_negative_amount_rejects_negative_and_non_numeric(bad_amount):
    with pytest.raises(ValueError):
        validate_non_negative_amount(bad_amount, "Planned")


def test_validate_non_negative_amount_allows_zero():
    assert validate_non_negative_amount(0, "Planned") == 0.0
    assert validate_non_negative_amount("0", "Planned") == 0.0


@pytest.mark.parametrize("bad_travellers", ["", "two", None, True, 0, -2, 3.5, "3.5", MAX_TRAVELLERS + 1])
def test_validate_positive_int_rejects_invalid_travellers(bad_travellers):
    with pytest.raises(ValueError):
        validate_positive_int(bad_travellers, "Travellers", min_value=1, max_value=MAX_TRAVELLERS)


@pytest.mark.parametrize(
    "days,nights",
    [
        (0, 0),
        (-1, 0),
        ("abc", 0),
        (3, -1),
        (2, 3),
        (MAX_TRIP_DAYS + 1, 1),
    ],
)
def test_validate_trip_duration_rejects_invalid_combinations(days, nights):
    with pytest.raises(ValueError):
        validate_trip_duration(days, nights)


@pytest.mark.parametrize("days,nights", [(1, 0), (1, 1), (4, 3), (MAX_TRIP_DAYS, MAX_TRIP_DAYS)])
def test_validate_trip_duration_accepts_valid_combinations(days, nights):
    assert validate_trip_duration(days, nights) == (days, nights)


def test_validate_choice_case_insensitive_and_invalid():
    assert validate_choice("standard", VALID_TRAVEL_CATEGORIES, "Category") == "Standard"
    with pytest.raises(ValueError):
        validate_choice("Luxury", VALID_TRAVEL_CATEGORIES, "Category")


@pytest.mark.parametrize("bad_email", ["", "plainaddress", "user@", "@domain.com", "user@domain", "a b@c.com"])
def test_validate_email_rejects_invalid_addresses(bad_email):
    with pytest.raises(ValueError):
        validate_email(bad_email)


def test_validate_developer_config_checks_all_required_fields():
    valid = {
        "developer_name": "Ali Khan",
        "github_username": "alikhan",
        "email": "ali@example.com",
    }
    assert validate_developer_config(valid) == valid

    with pytest.raises(ValueError):
        validate_developer_config({"developer_name": "", "github_username": "u", "email": "a@b.com"})
    with pytest.raises(ValueError):
        validate_developer_config({"developer_name": "Ali", "github_username": "u", "email": "bad"})


@pytest.mark.parametrize("bad_date", ["", "28-11-2026", "2026/11/28", "2026-13-01", "not-a-date"])
def test_validate_date_string_rejects_invalid_dates(bad_date):
    with pytest.raises(ValueError):
        validate_date_string(bad_date)


def test_validate_budget_month():
    assert validate_budget_month("2026-11") == "2026-11"
    assert validate_budget_month("November 2026") == "November 2026"
    with pytest.raises(ValueError):
        validate_budget_month("2026-13")

