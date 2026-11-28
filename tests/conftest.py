"""Shared Pytest fixtures using isolated tmp_path directories."""

import json
from pathlib import Path
import shutil

import pytest

from models.destination import Destination
from services.budget_manager import MonthlyBudgetManager
from services.trip_planner import TripPlanner
from utils.data_manager import DataManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def isolated_env(tmp_path: Path) -> DataManager:
    """Provide a DataManager rooted at tmp_path with destinations and developer config."""
    data_dir = tmp_path / "data"
    config_dir = tmp_path / "config"
    reports_dir = tmp_path / "reports"
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(PROJECT_ROOT / "data" / "destinations.json", data_dir / "destinations.json")
    (data_dir / "trips.json").write_text("[]\n", encoding="utf-8")
    (data_dir / "budgets.json").write_text("[]\n", encoding="utf-8")
    (data_dir / "reports.json").write_text("[]\n", encoding="utf-8")

    dev_config = {
        "developer_name": "Muhammad Wasi Faiz",
        "github_username": "muhammadwasifaiz",
        "email": "m.wasifaizklasson92@gmail.com",
    }
    (config_dir / "developer.json").write_text(json.dumps(dev_config, indent=2), encoding="utf-8")
    return DataManager(base_dir=tmp_path)


@pytest.fixture
def sample_destination() -> Destination:
    """Return a clean sample Destination object for deterministic calculator tests."""
    return Destination(
        name="Murree",
        region="Punjab (Galiyat)",
        category="Mountains",
        transport_cost_per_person=3500,
        accommodation_cost_per_room_night=7500,
        food_cost_per_person_day=2200,
        activities_cost_per_person=1800,
        misc_cost=1500,
        room_capacity=3,
        supported_travel_categories=["Budget", "Standard", "Premium"],
        supported_transport_options=["Bus", "Private Car"],
        supported_accommodation_options=["Guest House", "Standard Hotel", "Resort"],
        highlights=["Mall Road", "Patriata Chairlift", "Kashmir Point"],
    )


@pytest.fixture
def trip_planner(isolated_env: DataManager) -> TripPlanner:
    """Provide a TripPlanner backed by isolated tmp_path storage."""
    return TripPlanner(data_manager=isolated_env)


@pytest.fixture
def budget_manager(isolated_env: DataManager) -> MonthlyBudgetManager:
    """Provide a MonthlyBudgetManager backed by isolated tmp_path storage."""
    return MonthlyBudgetManager(data_manager=isolated_env)

