"""Monthly Budget domain model with categories, expenses, and collections."""

from collections import Counter, defaultdict

from models.base import BaseRecord
from models.expense import Expense
from utils.validators import (
    VALID_BUDGET_TYPES,
    validate_budget_month,
    validate_choice,
    validate_non_empty_text,
    validate_non_negative_amount,
    validate_positive_amount,
)

HOME_KITCHEN_CATEGORIES = (
    "Grocery",
    "Electricity",
    "Gas",
    "Water",
    "Internet",
    "Rent",
    "Kitchen Supplies",
    "Medical Expenses",
    "Transportation",
    "Emergency Savings",
    "Other Expenses",
)

PERSONAL_FINANCE_CATEGORIES = (
    "Cosmetics & Personal Care",
    "Fitness & Gym",
    "Health & Medical",
    "Shopping",
    "Clothing",
    "Food & Restaurants",
    "Transportation",
    "Education",
    "Entertainment",
    "Investments & Savings",
    "Other Expenses",
)

DEFAULT_CATEGORIES_BY_TYPE = {
    "Home & Kitchen": HOME_KITCHEN_CATEGORIES,
    "Personal Finance": PERSONAL_FINANCE_CATEGORIES,
}


class Budget(BaseRecord):
    """Represents a monthly budget with planned category allocations and actual expenses."""

    def __init__(
        self,
        month: str,
        budget_type: str,
        total_available: float,
        categories: dict[str, float] | None = None,
        expenses: list[Expense] | None = None,
        record_id: str | None = None,
        created_at: str | None = None,
        confirmed: bool = False,
    ) -> None:
        super().__init__(
            record_id=record_id,
            created_at=created_at,
            confirmed=confirmed,
            prefix="BUD",
        )
        self._month = validate_budget_month(month)
        self._budget_type = validate_choice(budget_type, VALID_BUDGET_TYPES, "Budget type")
        self._total_available = validate_positive_amount(
            total_available, "Total monthly available amount"
        )

        self._categories: dict[str, float] = {}
        if categories is not None:
            for name, planned in categories.items():
                self.add_category(name, planned)
        else:
            for default_cat in DEFAULT_CATEGORIES_BY_TYPE[self._budget_type]:
                self._categories[default_cat] = 0.0

        self._expenses: list[Expense] = []
        self._expense_ids: set[str] = set()
        if expenses:
            for exp in expenses:
                self._register_expense(exp)

    @property
    def budget_id(self) -> str:
        return self._record_id

    @property
    def month(self) -> str:
        return self._month

    @property
    def budget_type(self) -> str:
        return self._budget_type

    @property
    def total_available(self) -> float:
        return self._total_available

    @property
    def categories(self) -> dict[str, float]:
        return dict(self._categories)

    @property
    def expenses(self) -> list[Expense]:
        return list(self._expenses)

    def _find_category_key(self, category_name: str) -> str | None:
        cleaned = validate_non_empty_text(category_name, "Category name")
        lookup = {key.lower(): key for key in self._categories}
        return lookup.get(cleaned.lower())

    def add_category(self, category_name: str, planned_amount: float = 0.0) -> str:
        """Add a new category with duplicate checking (case-insensitive)."""
        cleaned = validate_non_empty_text(category_name, "Category name")
        if self._find_category_key(cleaned) is not None:
            raise ValueError(f"Category '{cleaned}' already exists in this budget.")
        validated_planned = validate_non_negative_amount(planned_amount, "Planned category amount")
        self._categories[cleaned] = validated_planned
        self.unconfirm()
        return cleaned

    def set_planned_amount(self, category_name: str, planned_amount: float) -> None:
        """Set or update the planned amount for an existing category."""
        key = self._find_category_key(category_name)
        if key is None:
            raise KeyError(f"Category '{category_name}' does not exist.")
        self._categories[key] = validate_non_negative_amount(
            planned_amount, "Planned category amount"
        )
        self.unconfirm()

    def update_category(
        self,
        old_name: str,
        new_name: str | None = None,
        planned_amount: float | None = None,
    ) -> str:
        """Rename a category and/or update its planned allocation."""
        key = self._find_category_key(old_name)
        if key is None:
            raise KeyError(f"Category '{old_name}' does not exist.")

        target_key = key
        if new_name is not None:
            cleaned_new = validate_non_empty_text(new_name, "New category name")
            existing = self._find_category_key(cleaned_new)
            if existing is not None and existing != key:
                raise ValueError(f"Category '{cleaned_new}' already exists in this budget.")
            current_amount = self._categories.pop(key)
            self._categories[cleaned_new] = current_amount
            for exp in self._expenses:
                if exp.category == key:
                    exp.update(category=cleaned_new)
            target_key = cleaned_new

        if planned_amount is not None:
            self._categories[target_key] = validate_non_negative_amount(
                planned_amount, "Planned category amount"
            )
        self.unconfirm()
        return target_key

    def remove_category(self, category_name: str) -> None:
        """Remove an expense category if no actual expenses reference it."""
        key = self._find_category_key(category_name)
        if key is None:
            raise KeyError(f"Category '{category_name}' does not exist.")
        linked = [exp for exp in self._expenses if exp.category == key]
        if linked:
            raise ValueError(
                f"Cannot remove category '{key}' because it has {len(linked)} recorded expense(s). "
                "Delete or reassign those expenses first."
            )
        del self._categories[key]
        self.unconfirm()

    def _register_expense(self, expense: Expense) -> None:
        """Attach an Expense instance while enforcing category existence and unique IDs."""
        key = self._find_category_key(expense.category)
        if key is None:
            raise KeyError(f"Unknown budget category: '{expense.category}'.")
        if expense.expense_id in self._expense_ids:
            raise ValueError(f"Duplicate expense ID: '{expense.expense_id}'.")
        if expense.category != key:
            expense.update(category=key)
        self._expenses.append(expense)
        self._expense_ids.add(expense.expense_id)

    def add_expense(
        self,
        category: str,
        amount: float,
        description: str,
        date: str,
        expense_id: str | None = None,
    ) -> Expense:
        """Create and record a new expense against an existing budget category."""
        key = self._find_category_key(category)
        if key is None:
            raise KeyError(f"Unknown budget category: '{category}'.")
        if expense_id is not None:
            cleaned_id = validate_non_empty_text(expense_id, "Expense ID")
            if cleaned_id in self._expense_ids:
                raise ValueError(f"Duplicate expense ID: '{cleaned_id}'.")
            expense_id = cleaned_id

        expense = Expense(
            category=key,
            amount=amount,
            description=description,
            date=date,
            expense_id=expense_id,
        )
        self._register_expense(expense)
        self.unconfirm()
        return expense

    def get_expense(self, expense_id: str) -> Expense:
        """Retrieve an expense by ID or raise KeyError if missing."""
        cleaned_id = validate_non_empty_text(expense_id, "Expense ID")
        for exp in self._expenses:
            if exp.expense_id == cleaned_id:
                return exp
        raise KeyError(f"Expense ID '{cleaned_id}' was not found.")

    def update_expense(
        self,
        expense_id: str,
        category: str | None = None,
        amount: float | None = None,
        description: str | None = None,
        date: str | None = None,
    ) -> Expense:
        """Update an existing expense record safely."""
        expense = self.get_expense(expense_id)
        resolved_category = None
        if category is not None:
            resolved_category = self._find_category_key(category)
            if resolved_category is None:
                raise KeyError(f"Unknown budget category: '{category}'.")
        expense.update(
            category=resolved_category,
            amount=amount,
            description=description,
            date=date,
        )
        self.unconfirm()
        return expense

    def delete_expense(self, expense_id: str) -> Expense:
        """Delete an expense by ID and return the removed Expense."""
        cleaned_id = validate_non_empty_text(expense_id, "Expense ID")
        for idx, exp in enumerate(self._expenses):
            if exp.expense_id == cleaned_id:
                removed = self._expenses.pop(idx)
                self._expense_ids.discard(cleaned_id)
                self.unconfirm()
                return removed
        raise KeyError(f"Expense ID '{cleaned_id}' was not found.")

    def get_expenses_by_category(self) -> defaultdict[str, list[Expense]]:
        """Group recorded expenses by category using collections.defaultdict."""
        grouped: defaultdict[str, list[Expense]] = defaultdict(list)
        for exp in self._expenses:
            grouped[exp.category].append(exp)
        return grouped

    def get_category_totals(self) -> Counter:
        """Aggregate actual expense totals per category using collections.Counter."""
        totals: Counter = Counter()
        for exp in self._expenses:
            totals[exp.category] += exp.amount
        return Counter({cat: round(val, 2) for cat, val in totals.items()})

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "budget_id": self._record_id,
                "month": self._month,
                "budget_type": self._budget_type,
                "total_available": self._total_available,
                "categories": dict(self._categories),
                "expenses": [exp.to_dict() for exp in self._expenses],
            }
        )
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Budget":
        """Reconstruct a Budget and its Expense items from dictionary data."""
        if not isinstance(data, dict):
            raise ValueError("Budget record must be a dictionary.")
        expenses = [Expense.from_dict(item) for item in data.get("expenses", [])]
        return cls(
            month=data["month"],
            budget_type=data["budget_type"],
            total_available=data["total_available"],
            categories=data.get("categories"),
            expenses=expenses,
            record_id=data.get("budget_id") or data.get("record_id"),
            created_at=data.get("created_at"),
            confirmed=data.get("confirmed", False),
        )
