"""Domain models for Smart Life Planner."""

from models.base import BaseRecord
from models.budget import (
    DEFAULT_CATEGORIES_BY_TYPE,
    HOME_KITCHEN_CATEGORIES,
    PERSONAL_FINANCE_CATEGORIES,
    Budget,
)
from models.destination import Destination
from models.expense import Expense
from models.trip import TripPlan

__all__ = [
    "BaseRecord",
    "Budget",
    "DEFAULT_CATEGORIES_BY_TYPE",
    "Destination",
    "Expense",
    "HOME_KITCHEN_CATEGORIES",
    "PERSONAL_FINANCE_CATEGORIES",
    "TripPlan",
]
