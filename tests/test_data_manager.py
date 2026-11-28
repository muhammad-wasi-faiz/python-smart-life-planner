"""Tests for DataManager persistence, corrupted JSON handling, and config checks."""

import json
from pathlib import Path

import pytest

from services.budget_manager import MonthlyBudgetManager
from services.trip_planner import TripPlanner
from utils.data_manager import DataCorruptedError, DataManager


def test_missing_and_empty_json_handled_safely(tmp_path: Path):
    dm = DataManager(base_dir=tmp_path)
    assert dm.load_json(tmp_path / "missing.json", default=[]) == []

    empty_file = tmp_path / "empty.json"
    empty_file.write_text("   ", encoding="utf-8")
    assert dm.load_json(empty_file, default={"ok": False}) == {"ok": False}

    with pytest.raises(DataCorruptedError):
        dm.load_json(empty_file, raise_on_corrupt=True)


def test_corrupted_json_trips_and_budgets_do_not_crash(isolated_env: DataManager):
    isolated_env.trips_file.write_text("{corrupt json!!!", encoding="utf-8")
    isolated_env.budgets_file.write_text("[{\"month\": 123}]", encoding="utf-8")

    planner = TripPlanner(data_manager=isolated_env)
    assert planner.confirmed_trips == []
    assert planner.load_warnings

    manager = MonthlyBudgetManager(data_manager=isolated_env)
    assert manager.budgets == []
    assert manager.load_warnings


def test_developer_config_validation_and_missing_file(tmp_path: Path):
    dm = DataManager(base_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        dm.load_developer_config()

    (tmp_path / "config").mkdir(parents=True)
    dm.developer_config_file.write_text(
        json.dumps({"developer_name": "Test", "github_username": "dev", "email": "not-an-email"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Invalid email"):
        dm.load_developer_config()


def test_reports_directory_created_and_csv_export(tmp_path: Path):
    dm = DataManager(base_dir=tmp_path)
    assert not dm.reports_dir.exists()
    dm.ensure_directories()
    assert dm.reports_dir.exists()

    csv_path = dm.export_expenses_csv(
        tmp_path / "exports" / "expenses.csv",
        [{"expense_id": "EXP-1", "date": "2026-11-10", "category": "Grocery", "description": "Milk", "amount": 500}],
    )
    content = csv_path.read_text(encoding="utf-8")
    assert "EXP-1,2026-11-10,Grocery,Milk,500" in content

