"""Tests for MonthlyBudgetManager, Budget, Expense, and overspending detection."""

import pytest

from services.budget_manager import MonthlyBudgetManager
from utils.data_manager import DataManager


@pytest.mark.parametrize("bad_budget", [0, -100, "", "abc"])
def test_create_budget_rejects_invalid_amounts(budget_manager: MonthlyBudgetManager, bad_budget):
    with pytest.raises(ValueError):
        budget_manager.create_budget("2026-11", "Home & Kitchen", bad_budget)


def test_categories_custom_duplicate_and_over_allocation(budget_manager: MonthlyBudgetManager):
    budget = budget_manager.create_budget("2026-11", "Home & Kitchen", 80000)
    assert "Grocery" in budget.categories

    added = budget_manager.add_category("Solar Maintenance", 15000)
    assert added == "Solar Maintenance"

    with pytest.raises(ValueError, match="already exists"):
        budget_manager.add_category("solar maintenance", 5000)

    with pytest.raises(ValueError, match="cannot be negative"):
        budget_manager.set_planned_amount("Grocery", -500)

    # Planned exceeds total_available -> flagged as is_over_allocated
    budget_manager.set_planned_amount("Rent", 75000)
    summary = budget_manager.calculate_summary()
    assert summary.total_planned == 90000.0
    assert summary.is_over_allocated is True
    assert summary.unallocated_amount == -10000.0


def test_expense_crud_and_duplicate_or_missing_ids(budget_manager: MonthlyBudgetManager):
    budget_manager.create_budget("2026-11", "Personal Finance", 60000)
    exp1 = budget_manager.record_expense(
        category="Fitness & Gym",
        amount=4500,
        description="Monthly gym fee",
        date="2026-11-05",
        expense_id="EXP-101",
    )
    assert exp1.expense_id == "EXP-101"

    with pytest.raises(ValueError, match="Duplicate expense ID"):
        budget_manager.record_expense(
            category="Education",
            amount=3000,
            description="Books",
            date="2026-11-06",
            expense_id="EXP-101",
        )

    updated = budget_manager.update_expense("EXP-101", amount=5000, description="Gym + Trainer")
    assert updated.amount == 5000.0

    with pytest.raises(KeyError):
        budget_manager.update_expense("EXP-999", amount=100)
    with pytest.raises(KeyError):
        budget_manager.delete_expense("EXP-999")

    removed = budget_manager.delete_expense("EXP-101")
    assert removed.expense_id == "EXP-101"
    assert budget_manager.get_all_expenses() == []


def test_summary_savings_and_overspending_calculations(isolated_env: DataManager):
    manager = MonthlyBudgetManager(data_manager=isolated_env)
    budget = manager.create_budget("2026-11", "Home & Kitchen", 100000)
    manager.set_planned_amount("Grocery", 25000)
    manager.set_planned_amount("Electricity", 15000)
    manager.set_planned_amount("Rent", 35000)

    # Empty expenses -> 100% savings
    empty_summary = manager.calculate_summary()
    assert empty_summary.total_actual == 0.0
    assert empty_summary.savings == 100000.0
    assert empty_summary.savings_percentage == 100.0

    # Category overspending on Grocery (30k actual vs 25k planned), still overall within 100k
    manager.record_expense("Grocery", 18000, "Supermarket", "2026-11-02")
    manager.record_expense("Grocery", 12000, "Produce & meat", "2026-11-15")
    manager.record_expense("Electricity", 10000, "IESCO bill", "2026-11-10")
    manager.record_expense("Rent", 35000, "Monthly rent", "2026-11-01")

    summary = manager.calculate_summary()
    assert summary.total_planned == 75000.0
    assert summary.total_actual == 75000.0
    assert summary.remaining_balance == 25000.0
    assert summary.savings == 25000.0
    assert summary.savings_percentage == 25.0
    assert summary.is_overall_overspent is False
    assert [c.category for c in summary.overspending_categories] == ["Grocery"]
    assert summary.overspending_categories[0].overspent_amount == 5000.0

    # Spending exact remaining 25,000 -> zero savings
    manager.record_expense("Medical Expenses", 25000, "Checkup", "2026-11-20")
    zero_sav = manager.calculate_summary()
    assert zero_sav.remaining_balance == 0.0
    assert zero_sav.savings == 0.0
    assert zero_sav.savings_percentage == 0.0

    # Spending more -> overall overspent
    manager.record_expense("Internet", 5000, "Fiber bill", "2026-11-22")
    over_summary = manager.calculate_summary()
    assert over_summary.is_overall_overspent is True
    assert over_summary.remaining_balance == -5000.0
    assert over_summary.savings == 0.0

    # Reload from budgets.json
    reloaded = MonthlyBudgetManager(data_manager=isolated_env)
    assert len(reloaded.budgets) == 1
    assert reloaded.budgets[0].budget_id == budget.budget_id
    assert len(reloaded.budgets[0].expenses) == 6

