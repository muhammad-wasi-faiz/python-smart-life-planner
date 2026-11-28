"""Expense domain model for Monthly Budget Manager."""

from models.base import BaseRecord
from utils.validators import (
    validate_date_string,
    validate_non_empty_text,
    validate_positive_amount,
)


class Expense(BaseRecord):
    """Represents a single recorded monthly financial expense."""

    def __init__(
        self,
        category: str,
        amount: float,
        description: str,
        date: str,
        expense_id: str | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(
            record_id=expense_id,
            created_at=created_at,
            confirmed=True,
            prefix="EXP",
        )
        self._category = validate_non_empty_text(category, "Expense category")
        self._amount = validate_positive_amount(amount, "Expense amount")
        self._description = validate_non_empty_text(description, "Expense description")
        self._date = validate_date_string(date, "Expense date")

    @property
    def expense_id(self) -> str:
        return self._record_id

    @property
    def category(self) -> str:
        return self._category

    @property
    def amount(self) -> float:
        return self._amount

    @property
    def description(self) -> str:
        return self._description

    @property
    def date(self) -> str:
        return self._date

    def update(
        self,
        category: str | None = None,
        amount: float | None = None,
        description: str | None = None,
        date: str | None = None,
    ) -> None:
        """Update expense attributes with full validation."""
        new_cat = (
            validate_non_empty_text(category, "Expense category")
            if category is not None
            else self._category
        )
        new_amt = (
            validate_positive_amount(amount, "Expense amount")
            if amount is not None
            else self._amount
        )
        new_desc = (
            validate_non_empty_text(description, "Expense description")
            if description is not None
            else self._description
        )
        new_date = (
            validate_date_string(date, "Expense date")
            if date is not None
            else self._date
        )
        self._category = new_cat
        self._amount = new_amt
        self._description = new_desc
        self._date = new_date

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "expense_id": self._record_id,
                "category": self._category,
                "amount": self._amount,
                "description": self._description,
                "date": self._date,
            }
        )
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Expense":
        """Reconstruct an Expense from persisted dictionary data."""
        if not isinstance(data, dict):
            raise ValueError("Expense record must be a dictionary.")
        return cls(
            category=data["category"],
            amount=data["amount"],
            description=data["description"],
            date=data["date"],
            expense_id=data.get("expense_id") or data.get("record_id"),
            created_at=data.get("created_at"),
        )
