"""JSON/CSV data persistence layer separated from business logic."""

import csv
import json
from pathlib import Path
from typing import Any

from utils.validators import validate_developer_config


class DataCorruptedError(ValueError):
    """Raised when a persisted data file contains malformed or invalid data."""


class DataManager:
    """Handles loading and saving JSON/CSV records safely across the application."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self._base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent.parent
        self._data_dir = self._base_dir / "data"
        self._config_dir = self._base_dir / "config"
        self._reports_dir = self._base_dir / "reports"

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    @property
    def data_dir(self) -> Path:
        return self._data_dir

    @property
    def reports_dir(self) -> Path:
        return self._reports_dir

    @property
    def destinations_file(self) -> Path:
        return self._data_dir / "destinations.json"

    @property
    def trips_file(self) -> Path:
        return self._data_dir / "trips.json"

    @property
    def budgets_file(self) -> Path:
        return self._data_dir / "budgets.json"

    @property
    def reports_index_file(self) -> Path:
        return self._data_dir / "reports.json"

    @property
    def developer_config_file(self) -> Path:
        return self._config_dir / "developer.json"

    def ensure_directories(self) -> None:
        """Create required directories if they do not exist."""
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._config_dir.mkdir(parents=True, exist_ok=True)
        self._reports_dir.mkdir(parents=True, exist_ok=True)

    def load_json(
        self,
        filepath: str | Path,
        default: Any = None,
        raise_on_corrupt: bool = False,
    ) -> Any:
        """Load JSON safely, handling missing, empty, or corrupted files."""
        path = Path(filepath)
        if not path.exists():
            return [] if default is None else default

        try:
            raw = path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            if raise_on_corrupt:
                raise DataCorruptedError(f"Unable to read file '{path}': {exc}") from exc
            return [] if default is None else default

        if not raw:
            if raise_on_corrupt:
                raise DataCorruptedError(f"Data file '{path}' is empty.")
            return [] if default is None else default

        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            if raise_on_corrupt:
                raise DataCorruptedError(f"Corrupted JSON in '{path}': {exc}") from exc
            return [] if default is None else default

    def save_json(self, filepath: str | Path, data: Any) -> Path:
        """Persist data as formatted JSON, creating parent directories if needed."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(data, indent=2, ensure_ascii=False)
        path.write_text(serialized + "\n", encoding="utf-8")
        return path

    def load_destinations_raw(self, raise_on_corrupt: bool = True) -> tuple[list[dict], str]:
        """Load raw destination dictionaries and disclaimer from destinations.json."""
        payload = self.load_json(
            self.destinations_file,
            default={"destinations": [], "disclaimer": ""},
            raise_on_corrupt=raise_on_corrupt,
        )
        if isinstance(payload, list):
            return payload, "Costs are estimated averages in PKR, not guaranteed market prices."
        if not isinstance(payload, dict):
            if raise_on_corrupt:
                raise DataCorruptedError("destinations.json must contain a JSON object or list.")
            return [], ""
        destinations = payload.get("destinations", [])
        if not isinstance(destinations, list):
            if raise_on_corrupt:
                raise DataCorruptedError("'destinations' field must be a list.")
            return [], ""
        disclaimer = str(
            payload.get(
                "disclaimer",
                "Costs are estimated averages in PKR, not guaranteed market prices.",
            )
        )
        return destinations, disclaimer

    def load_trips_raw(self) -> tuple[list[dict], list[str]]:
        """Load saved trip records safely, returning (valid_records, warnings)."""
        warnings: list[str] = []
        if not self.trips_file.exists():
            return [], warnings
        try:
            data = self.load_json(self.trips_file, default=[], raise_on_corrupt=True)
        except DataCorruptedError as exc:
            warnings.append(str(exc))
            return [], warnings

        if not isinstance(data, list):
            warnings.append("trips.json root must be a list; initialized empty trip history.")
            return [], warnings
        valid = [item for item in data if isinstance(item, dict)]
        if len(valid) != len(data):
            warnings.append("Skipped malformed non-object entries in trips.json.")
        return valid, warnings

    def save_trips_raw(self, trips: list[dict]) -> Path:
        """Save confirmed trip dictionaries to trips.json."""
        return self.save_json(self.trips_file, trips)

    def load_budgets_raw(self) -> tuple[list[dict], list[str]]:
        """Load saved budget records safely, returning (valid_records, warnings)."""
        warnings: list[str] = []
        if not self.budgets_file.exists():
            return [], warnings
        try:
            data = self.load_json(self.budgets_file, default=[], raise_on_corrupt=True)
        except DataCorruptedError as exc:
            warnings.append(str(exc))
            return [], warnings

        if not isinstance(data, list):
            warnings.append("budgets.json root must be a list; initialized empty budget history.")
            return [], warnings
        valid = [item for item in data if isinstance(item, dict)]
        if len(valid) != len(data):
            warnings.append("Skipped malformed non-object entries in budgets.json.")
        return valid, warnings

    def save_budgets_raw(self, budgets: list[dict]) -> Path:
        """Save monthly budget dictionaries to budgets.json."""
        return self.save_json(self.budgets_file, budgets)

    def load_reports_index(self) -> list[dict]:
        """Load previously generated report metadata references safely."""
        data = self.load_json(self.reports_index_file, default=[], raise_on_corrupt=False)
        if not isinstance(data, list):
            return []
        return [entry for entry in data if isinstance(entry, dict)]

    def append_report_reference(self, reference: dict) -> Path:
        """Append a report metadata reference to data/reports.json."""
        records = self.load_reports_index()
        records.append(reference)
        return self.save_json(self.reports_index_file, records)

    def load_developer_config(self) -> dict:
        """Load and validate config/developer.json."""
        if not self.developer_config_file.exists():
            raise FileNotFoundError(
                f"Developer configuration file not found: {self.developer_config_file}"
            )
        config = self.load_json(
            self.developer_config_file,
            default={},
            raise_on_corrupt=True,
        )
        return validate_developer_config(config)

    def export_expenses_csv(self, filepath: str | Path, expenses: list[dict]) -> Path:
        """Export expense records to a CSV file."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = ["expense_id", "date", "category", "description", "amount"]
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for exp in expenses:
                writer.writerow({key: exp.get(key, "") for key in fieldnames})
        return path
