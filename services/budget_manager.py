"""Monthly Budget Manager service for household and personal finances."""

from collections import defaultdict, deque, namedtuple

from models.budget import Budget
from models.expense import Expense
from utils.calculations import calculate_percentage, round_pkr
from utils.data_manager import DataManager

CategoryBreakdown = namedtuple(
    "CategoryBreakdown",
    [
        "category",
        "planned",
        "actual",
        "difference",
        "is_overspent",
        "overspent_amount",
    ],
)

BudgetSummary = namedtuple(
    "BudgetSummary",
    [
        "budget_id",
        "month",
        "budget_type",
        "total_available",
        "total_planned",
        "total_actual",
        "remaining_balance",
        "unallocated_amount",
        "savings",
        "savings_percentage",
        "is_overall_overspent",
        "is_over_allocated",
        "overspending_categories",
        "category_breakdowns",
    ],
)


class MonthlyBudgetManager:
    """Manages monthly budgets, categories, expenses, overspending, and persistence."""

    def __init__(self, data_manager: DataManager | None = None) -> None:
        self._data_manager = data_manager or DataManager()
        self._budgets: list[Budget] = []
        self._active_budget: Budget | None = None
        self._load_warnings: list[str] = []
        self._activity_log: deque[str] = deque(maxlen=50)
        self.reload_budgets()

    @property
    def budgets(self) -> list[Budget]:
        return list(self._budgets)

    @property
    def active_budget(self) -> Budget | None:
        return self._active_budget

    @property
    def load_warnings(self) -> list[str]:
        return list(self._load_warnings)

    @property
    def activity_log(self) -> list[str]:
        return list(self._activity_log)

    def reload_budgets(self) -> None:
        """Load saved monthly budgets from JSON safely."""
        self._load_warnings.clear()
        raw_budgets, warnings = self._data_manager.load_budgets_raw()
        self._load_warnings.extend(warnings)
        self._budgets = []
        for entry in raw_budgets:
            try:
                self._budgets.append(Budget.from_dict(entry))
            except (KeyError, ValueError, TypeError) as exc:
                self._load_warnings.append(f"Skipped corrupted saved budget record: {exc}")

    def _require_active_budget(self, budget: Budget | None = None) -> Budget:
        target = budget or self._active_budget
        if target is None:
            raise ValueError("No active monthly budget selected. Create or load a budget first.")
        return target

    def create_budget(
        self,
        month: str,
        budget_type: str,
        total_available: float,
        custom_categories: dict[str, float] | None = None,
    ) -> Budget:
        """Create a new monthly budget, set it active, and persist."""
        budget = Budget(
            month=month,
            budget_type=budget_type,
            total_available=total_available,
            confirmed=False,
        )
        if custom_categories:
            for name, planned in custom_categories.items():
                if name in budget.categories:
                    budget.set_planned_amount(name, planned)
                else:
                    budget.add_category(name, planned)

        self._budgets.append(budget)
        self._active_budget = budget
        self.save_budgets()
        self._activity_log.append(
            f"Created {budget.budget_type} budget for {budget.month} ({budget.budget_id})."
        )
        return budget

    def select_budget(self, budget_id: str) -> Budget:
        """Select a saved budget as active by ID."""
        for budget in self._budgets:
            if budget.budget_id == budget_id:
                self._active_budget = budget
                return budget
        raise KeyError(f"Budget ID '{budget_id}' not found.")

    def add_category(
        self,
        category_name: str,
        planned_amount: float = 0.0,
        budget: Budget | None = None,
    ) -> str:
        target = self._require_active_budget(budget)
        added = target.add_category(category_name, planned_amount)
        self.save_budgets()
        self._activity_log.append(f"Added category '{added}' to {target.budget_id}.")
        return added

    def set_planned_amount(
        self,
        category_name: str,
        planned_amount: float,
        budget: Budget | None = None,
    ) -> None:
        target = self._require_active_budget(budget)
        target.set_planned_amount(category_name, planned_amount)
        self.save_budgets()
        self._activity_log.append(
            f"Set planned amount for '{category_name}' in {target.budget_id}."
        )

    def update_category(
        self,
        old_name: str,
        new_name: str | None = None,
        planned_amount: float | None = None,
        budget: Budget | None = None,
    ) -> str:
        target = self._require_active_budget(budget)
        updated = target.update_category(old_name, new_name=new_name, planned_amount=planned_amount)
        self.save_budgets()
        self._activity_log.append(f"Updated category '{updated}' in {target.budget_id}.")
        return updated

    def remove_category(self, category_name: str, budget: Budget | None = None) -> None:
        target = self._require_active_budget(budget)
        target.remove_category(category_name)
        self.save_budgets()
        self._activity_log.append(f"Removed category '{category_name}' from {target.budget_id}.")

    def record_expense(
        self,
        category: str,
        amount: float,
        description: str,
        date: str,
        expense_id: str | None = None,
        budget: Budget | None = None,
    ) -> Expense:
        target = self._require_active_budget(budget)
        expense = target.add_expense(
            category=category,
            amount=amount,
            description=description,
            date=date,
            expense_id=expense_id,
        )
        self.save_budgets()
        self._activity_log.append(
            f"Recorded expense {expense.expense_id} ({expense.category}: PKR {expense.amount:,.2f})."
        )
        return expense

    def update_expense(
        self,
        expense_id: str,
        category: str | None = None,
        amount: float | None = None,
        description: str | None = None,
        date: str | None = None,
        budget: Budget | None = None,
    ) -> Expense:
        target = self._require_active_budget(budget)
        expense = target.update_expense(
            expense_id=expense_id,
            category=category,
            amount=amount,
            description=description,
            date=date,
        )
        self.save_budgets()
        self._activity_log.append(f"Updated expense {expense.expense_id} in {target.budget_id}.")
        return expense

    def delete_expense(self, expense_id: str, budget: Budget | None = None) -> Expense:
        target = self._require_active_budget(budget)
        removed = target.delete_expense(expense_id)
        self.save_budgets()
        self._activity_log.append(f"Deleted expense {removed.expense_id} from {target.budget_id}.")
        return removed

    def get_all_expenses(self, budget: Budget | None = None) -> list[Expense]:
        target = self._require_active_budget(budget)
        return target.expenses

    def get_expenses_by_category(
        self, budget: Budget | None = None
    ) -> defaultdict[str, list[Expense]]:
        target = self._require_active_budget(budget)
        return target.get_expenses_by_category()

    def calculate_summary(self, budget: Budget | None = None) -> BudgetSummary:
        """Compute category-wise and overall financial summary for a monthly budget."""
        target = self._require_active_budget(budget)
        category_totals = target.get_category_totals()

        breakdowns = [
            CategoryBreakdown(
                category=cat,
                planned=round_pkr(planned),
                actual=round_pkr(category_totals.get(cat, 0.0)),
                difference=round_pkr(planned - category_totals.get(cat, 0.0)),
                is_overspent=category_totals.get(cat, 0.0) > planned,
                overspent_amount=round_pkr(max(0.0, category_totals.get(cat, 0.0) - planned)),
            )
            for cat, planned in target.categories.items()
        ]

        total_planned = round_pkr(sum(item.planned for item in breakdowns))
        total_actual = round_pkr(sum(item.actual for item in breakdowns))
        remaining_balance = round_pkr(target.total_available - total_actual)
        unallocated_amount = round_pkr(target.total_available - total_planned)
        savings = round_pkr(max(0.0, remaining_balance))
        savings_percentage = calculate_percentage(savings, target.total_available)

        is_overall_overspent = total_actual > target.total_available
        is_over_allocated = total_planned > target.total_available
        overspending_categories = [item for item in breakdowns if item.is_overspent]

        return BudgetSummary(
            budget_id=target.budget_id,
            month=target.month,
            budget_type=target.budget_type,
            total_available=target.total_available,
            total_planned=total_planned,
            total_actual=total_actual,
            remaining_balance=remaining_balance,
            unallocated_amount=unallocated_amount,
            savings=savings,
            savings_percentage=savings_percentage,
            is_overall_overspent=is_overall_overspent,
            is_over_allocated=is_over_allocated,
            overspending_categories=overspending_categories,
            category_breakdowns=breakdowns,
        )

    def confirm_budget(self, budget: Budget | None = None) -> Budget:
        """Confirm the budget so it is finalized for official PDF reporting."""
        target = self._require_active_budget(budget)
        target.confirm()
        self.save_budgets()
        self._activity_log.append(f"Confirmed monthly budget {target.budget_id} ({target.month}).")
        return target

    def save_budgets(self) -> None:
        """Persist all monthly budget records to budgets.json."""
        self._data_manager.save_budgets_raw([b.to_dict() for b in self._budgets])
