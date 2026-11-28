<p align="center"><img src="assets/banner.svg" alt="banner" width="100%"></p>

<p align="center">
  <a href="http://127.0.0.1:8000" target="_blank" rel="noopener noreferrer">
    <img src="assets/live_preview_btn.svg" alt="Open Live Preview" width="250">
  </a>
  <br>
  <sub>Start the local server with <code>python main.py --web</code> (or <code>python web_app.py</code>) and click above to open <code>http://127.0.0.1:8000</code> with direct PDF downloads.</sub>
</p>

## 1. Project Overview

**Smart Life Planner** is a menu-driven Python 3.10+ application (with both an interactive CLI and a live local Web UI) that integrates domestic trip planning across Pakistan with monthly household and personal finance tracking, JSON persistence, ReportLab multi-page PDF reporting, and automated Pytest verification.

| Task / Module | Primary Files | Topic |
| :--- | :--- | :--- |
| **Module 1: Pakistan Trip Planner** | `models/destination.py`, `models/trip.py`, `services/trip_calculator.py`, `services/feasibility_checker.py`, `services/trip_optimizer.py`, `services/trip_planner.py` | Domestic trip costing, budget feasibility, dynamic optimization, day-wise itinerary, and draft confirmation |
| **Module 2: Monthly Budget Manager** | `models/expense.py`, `models/budget.py`, `services/budget_manager.py` | Household & personal monthly budgets, category allocations, expense CRUD, savings, and overspending detection |
| **Reports, Persistence, CLI & Web UI** | `main.py`, `web_app.py`, `web/index.html`, `services/report_generator.py`, `pdf/pdf_generator.py`, `utils/validators.py`, `utils/calculations.py`, `utils/data_manager.py` | Input validation, JSON/CSV persistence, confirmation-gated ReportLab PDFs with direct browser download, and interactive CLI/Web controllers |

<p align="center"><img src="assets/overview.svg" alt="Project Architecture Overview" width="100%"></p>

---

## 2. Folder Structure

```text
python-smart-life-planner/
|-- main.py
|-- web_app.py
|-- config/
|   |-- developer.json
|-- web/
|   |-- index.html
|-- assets/
|   |-- banner.svg
|   |-- live_preview_btn.svg
|   |-- overview.svg
|   |-- trip_planner_flow.svg
|   |-- budget_manager_flow.svg
|   |-- uml_diagram.svg
|-- models/
|   |-- __init__.py
|   |-- base.py
|   |-- destination.py
|   |-- expense.py
|   |-- trip.py
|   |-- budget.py
|-- services/
|   |-- __init__.py
|   |-- trip_planner.py
|   |-- trip_calculator.py
|   |-- feasibility_checker.py
|   |-- trip_optimizer.py
|   |-- budget_manager.py
|   |-- report_generator.py
|-- utils/
|   |-- __init__.py
|   |-- validators.py
|   |-- calculations.py
|   |-- data_manager.py
|-- pdf/
|   |-- __init__.py
|   |-- pdf_generator.py
|-- data/
|   |-- destinations.json
|   |-- trips.json
|   |-- budgets.json
|   |-- reports.json
|-- reports/
|   |-- .gitkeep
|-- tests/
|   |-- __init__.py
|   |-- conftest.py
|   |-- test_trip_planner.py
|   |-- test_trip_calculator.py
|   |-- test_feasibility_checker.py
|   |-- test_trip_optimizer.py
|   |-- test_budget_manager.py
|   |-- test_validators.py
|   |-- test_data_manager.py
|   |-- test_pdf_generator.py
|   |-- test_web_app.py
|-- requirements.txt
|-- .gitignore
|-- README.md
```

---

## 3. Task Breakdown

### Module 1: Pakistan Trip Planner

#### Summary
Evaluates trips across 9 Pakistani destinations (`Murree`, `Nathiagali`, `Swat`, `Kalam`, `Hunza`, `Skardu`, `Naran`, `Lahore`, `Islamabad`) stored in `data/destinations.json`. Computes transportation, room requirements, accommodation, food, activities, miscellaneous costs, and a `10%` emergency allowance, classifies affordability, ranks strictly feasible alternatives when over budget, generates day-wise itineraries, and manages draft-vs-confirmed state before PDF export.

#### Rules and Requirements
- Days (`1–30`) and nights (`0–days`) are tracked separately; a `0`-night trip always has `PKR 0.00` accommodation cost.
- Required rooms equal `ceiling(travellers / room_capacity)` when `nights > 0`.
- Travel category (`Budget = 0.85x`, `Standard = 1.00x`, `Premium = 1.45x`), transport (`Bus = 1.00x`, `Train = 1.10x`, `Private Car = 1.35x`, `Flight = 2.20x`), and accommodation (`Guest House = 0.85x`, `Standard Hotel = 1.00x`, `Resort = 1.50x`) must be supported by the selected destination.
- Feasibility classifies plans into `Within Budget`, `Exactly Within Budget`, or `Over Budget`.
- Optimizer recommendations (`Reduce Travellers`, `Reduce Duration`, `Change Destination`, `Adjust Preferences`) are returned only when their complete recalculated cost is `<= available_budget`.
- Destination costs in `data/destinations.json` are estimated planning averages in PKR, not guaranteed market prices.
- Cancelled or unconfirmed draft changes never overwrite a previously confirmed trip plan; final PDFs require confirmation.

#### Program Flow

<p align="center"><img src="assets/trip_planner_flow.svg" alt="Pakistan Trip Planner Flowchart" width="100%"></p>

#### Code Methods Description

| Method / Class | Purpose |
| :--- | :--- |
| `TripCostCalculator.calculate()` | Computes transport, room count, accommodation, food, activities, misc, `10%` emergency allowance, total cost, cost per person, and balance/shortage. |
| `TripFeasibilityChecker.evaluate()` | Classifies budget status, identifies top cost drivers, and flags when emergency allowance causes a shortfall. |
| `TripOptimizer.optimize()` | Evaluates budget increase, fewer travellers, shorter duration, alternative destinations, and preference changes, returning ranked affordable plans. |
| `TripPlanner.create_trip_plan()` | Validates inputs, evaluates breakdown/feasibility/itinerary, and stores an unconfirmed draft plan. |
| `TripPlanner.modify_draft()` / `cancel_draft()` | Recalculates single or multi-parameter changes on a cloned draft, or discards draft changes while preserving the confirmed plan. |
| `TripPlanner.confirm_draft()` | Marks the plan confirmed and persists it to `data/trips.json`. |
| `TripPlanner.generate_itinerary()` | Builds day-wise departure, sightseeing, accommodation, and return schedule adapted to days and nights. |

#### Input Validation
- Rejects empty, non-numeric, boolean, `NaN`/`Inf`, zero, or negative budgets via `validate_positive_amount()`.
- Rejects traveller counts outside `1–50` via `validate_positive_int()`.
- Rejects days outside `1–30`, negative nights, or `nights > days` via `validate_trip_duration()`.
- Rejects unknown destinations, unsupported transport/accommodation options, and missing destination cost fields.

#### Expected Results
- Feasible plans display an itemized PKR breakdown, remaining balance, and day-wise itinerary, and can be confirmed and exported to `reports/` via `PDFReportGenerator.generate_trip_pdf()`.
- Over-budget plans explain the exact PKR shortage and present ranked feasible alternatives (or report that no destination fits when even a 1-person day trip exceeds budget).

---

### Module 2: Monthly Budget Manager

#### Summary
Manages monthly household (`Home & Kitchen`) and personal (`Personal Finance`) budgets. Tracks planned allocations, supports custom categories, performs full CRUD on actual expense transactions, groups expenses using `collections.defaultdict` and `collections.Counter`, detects category-wise and overall overspending, computes savings percentage, persists records to `data/budgets.json`, and generates multi-page financial PDFs after confirmation.

#### Rules and Requirements
- Supports `Home & Kitchen` (11 default categories) and `Personal Finance` (11 default categories), plus custom user categories.
- Duplicate category names (case-insensitive) and duplicate expense IDs (`set` check) are rejected.
- Planned category amounts must be `>= 0`; actual expenses must be `> 0` with `YYYY-MM-DD` dates and an existing category.
- Categories cannot be removed while linked expenses exist.
- Flags `is_over_allocated` when `total_planned > total_available`, category overspending when `actual > planned`, and `is_overall_overspent` when `total_actual > total_available`.
- Savings equal `max(0.0, total_available - total_actual)` and `savings_percentage = (savings / total_available) * 100`.
- Budgets must be confirmed via `confirm_budget()` before generating a final Monthly Financial PDF.

#### Program Flow

<p align="center"><img src="assets/budget_manager_flow.svg" alt="Monthly Budget Manager Flowchart" width="100%"></p>

#### Code Methods Description

| Method / Class | Purpose |
| :--- | :--- |
| `MonthlyBudgetManager.create_budget()` | Creates a `Budget` (`Home & Kitchen` or `Personal Finance`), sets it active, and persists to `data/budgets.json`. |
| `MonthlyBudgetManager.add_category()` / `set_planned_amount()` | Adds custom categories (with duplicate checks) and updates planned PKR allocations. |
| `MonthlyBudgetManager.record_expense()` / `update_expense()` / `delete_expense()` | Performs validated CRUD operations on `Expense` records by unique `expense_id`. |
| `Budget.get_expenses_by_category()` / `get_category_totals()` | Groups `Expense` objects with `defaultdict(list)` and sums category totals with `Counter`. |
| `MonthlyBudgetManager.calculate_summary()` | Returns `BudgetSummary` with planned/actual totals, remaining balance, unallocated amount, savings %, and overspending alerts. |
| `MonthlyBudgetManager.confirm_budget()` | Confirms the active budget and saves it so `PDFReportGenerator.generate_budget_pdf()` can render the official report. |

#### Input Validation
- Rejects zero, negative, empty, or non-numeric monthly budgets via `validate_positive_amount()`.
- Rejects invalid month formats (`validate_budget_month()`), invalid dates (`validate_date_string()`), negative planned allocations, nonexistent expense IDs (`KeyError`), and duplicate expense IDs (`ValueError`).

#### Expected Results
- Displays category-wise planned vs. actual PKR tables, highlights `OVERSPENT` categories, reports savings percentage, and generates unique multi-page PDF reports with developer details in every page footer.

---

## 4. UML Diagram

A **UML Class Diagram** was chosen because the application is structured around encapsulated domain models (`BaseRecord` -> `TripPlan`, `Budget`, `Expense`; `Destination`), dedicated service classes (`TripCostCalculator`, `TripFeasibilityChecker`, `TripOptimizer`, `TripPlanner`, `MonthlyBudgetManager`), report inheritance (`BaseReportGenerator` -> `ReportGenerator`, `PDFReportGenerator`), and `SmartLifePlanner` orchestration.

<p align="center"><img src="assets/uml_diagram.svg" alt="Smart Life Planner UML Class Diagram" width="100%"></p>

---

## 5. Concepts and Techniques Used

- **Object-Oriented Programming (OOP):** Encapsulation via private attributes and `@property` getters (`Budget`, `TripPlan`, `Destination`), inheritance (`BaseRecord`, `BaseReportGenerator`), and composition (`Budget` -> `Expense`, `SmartLifePlanner` -> services).
- **`collections` Module:** `namedtuple` (`TripCostBreakdown`, `OptimizationAlternative`, `CategoryBreakdown`, `BudgetSummary`), `Counter` (actual totals per category), `defaultdict` (grouping expenses and indexing destinations by category), and `deque(maxlen=50)` (activity history).
- **Core Python Constructs:** Functions, loops, conditionals, list/dictionary comprehensions, sets (unique expense IDs and optimizer deduplication), tuples, string formatting (`PKR` currency helpers), and exception handling (`ValueError`, `KeyError`, `DataCorruptedError`, `PDFGenerationError`).
- **File Persistence & PDF Generation:** JSON/CSV I/O via `pathlib` and `json`/`csv`, atomic directory creation, corrupted-file recovery, and multi-page ReportLab PDF generation (`_FooterCanvas` two-pass `Page X of Y` + developer footer).
- **Automated Testing:** Parameterized unit, boundary, persistence, CLI, and PDF stream-decoding tests using `pytest` and `tmp_path`.

---

## 6. How to Run

### Requirements
- Python `3.10+` (verified on Python `3.12.10`)
- Dependencies in `requirements.txt`: `pytest>=8.0.0`, `reportlab>=4.0.0`

### Setup and Execution
```bash
git clone https://github.com/muhammadwasifaiz/python-smart-life-planner.git
cd python-smart-life-planner
pip install -r requirements.txt

# Run the interactive CLI application
python main.py

# Run the live local Web UI (with direct browser PDF downloads)
python main.py --web
# or directly:
python web_app.py --port 8000

# Run the automated test suite
python -m pytest -v
```

### Alternative Commands
```bash
# Linux / macOS
python3 main.py
python3 -m pytest -v

# Windows Python Launcher
py main.py
py -m pytest -v
```

### Developer Configuration
Update `config/developer.json` with your name, GitHub username, and email (never commit secrets or API keys):
```json
{
  "developer_name": "Muhammad Wasi Faiz",
  "github_username": "muhammadwasifaiz",
  "email": "m.wasifaizklasson92@gmail.com"
}
```

---

## 7. Sample Execution

### Module 1: Pakistan Trip Planner (Validation Failure + Over Budget + Optimization + Confirmation + PDF)
```text
--- Main Menu ---
1. Pakistan Trip Planner
2. Monthly Budget Manager
3. View Previous Reports
4. Developer Information
5. Exit
Choose an option (1-5): 9
  [!] Invalid menu option. Please enter a number between 1 and 5.

--- Plan a New Pakistan Trip ---
Available budget (PKR): -500
  [!] Available budget must be greater than zero.
Available budget (PKR): 90000
Number of travellers (1-50): 0
  [!] Travellers must be at least 1.
Number of travellers (1-50): 4
Select Destination: 5 (Hunza) | Departure city: Islamabad
Number of days (1-30): 4
Number of nights (0 for day trip, <= days): 5
  [!] Number of nights cannot exceed the number of days.
Number of days (1-30): 4
Number of nights (0 for day trip, <= days): 3

====================================================================
Trip Summary: Hunza | 4 Day(s) / 3 Night(s) | 4 Traveller(s)
Departure: Islamabad | Category: Standard | Transport: Bus | Stay: Standard Hotel
--------------------------------------------------------------------
  Transportation (PKR 14,000.00 x 4): PKR 56,000.00
  Accommodation (2 room(s) x 3 night(s)): PKR 72,000.00
  Food (PKR 3,000.00 x 4 x 4 day(s)): PKR 48,000.00
  Activities & Sightseeing:  PKR 16,000.00
  Miscellaneous:             PKR 3,500.00
  Emergency Allowance (10%): PKR 19,550.00
--------------------------------------------------------------------
  Total Estimated Cost:      PKR 215,050.00 (Per Person: PKR 53,762.50)
  Available Budget:          PKR 90,000.00
  Feasibility Status:        Over Budget
  Trip exceeds your available budget by PKR 125,050.00 (Total: PKR 215,050.00 vs Budget: PKR 90,000.00).
  * Primary cost drivers: Accommodation (PKR 72,000.00), Transportation (PKR 56,000.00), Food (PKR 48,000.00).
====================================================================

--- Intelligent Optimization & Feasible Alternatives ---
1. Increase Budget: Minimum required PKR 215,050.00 (+ PKR 125,050.00 needed).
2. Ranked Feasible Alternatives (strictly within your available budget):
   [1] Reduce Travellers: Reduce travellers to 1 for Hunza | Pax: 1, 4D/3N | Standard/Bus/Standard Hotel | Cost: PKR 76,450.00 | Remaining: PKR 13,550.00 (Score: 71.26)
Enter alternative number to apply to draft (or press Enter to keep current draft): 1

  Feasibility Status:        Within Budget
  Trip is feasible with PKR 13,550.00 remaining.
Confirm and save this trip plan now? (y/n): y
  [OK] Trip plan TRIP-42631BA8 confirmed and saved.
  [OK] Trip PDF report generated: ...\reports\trip_plan_Hunza_20261128_100843.pdf
```

### Module 2: Monthly Budget Manager (Overspending Detection + Confirmation + PDF + Reports + Dev Info)
```text
--- Create Monthly Budget ---
Budget month (YYYY-MM or 'Month YYYY', e.g., 2026-11): 2026-11
Select Budget Type: 1 (Home & Kitchen)
Total monthly available amount (PKR): 90000
  [OK] Created Home & Kitchen budget BUD-E58E56DA for 2026-11.
  [OK] Recorded expense EXP-B6527517: PKR 24,000.00 in Grocery.
  [OK] Recorded expense EXP-D42AA37B: PKR 35,000.00 in Rent.

========================================================================
Monthly Financial Summary — 2026-11 (Home & Kitchen)
------------------------------------------------------------------------
  Total Available Budget:   PKR 90,000.00
  Total Planned Expenses:   PKR 55,000.00
  Total Actual Expenses:    PKR 59,000.00
  Remaining Balance:        PKR 31,000.00
  Unallocated Amount:       PKR 35,000.00
  Savings:                  PKR 31,000.00 (34.44%)
------------------------------------------------------------------------
Category                           Planned        Actual          Diff  Status
Grocery                      PKR 20,000.00 PKR 24,000.00 -PKR 4,000.00  OVERSPENT
Rent                         PKR 35,000.00 PKR 35,000.00      PKR 0.00  OK
========================================================================
Confirm this monthly budget and generate PDF report? (y/n): y
  [OK] Monthly Financial PDF generated: ...\reports\monthly_budget_2026-11_20261128_100843.pdf

--- Previously Generated Reports ---
  1. [SLP-BUD-20261128-9406D2] Monthly Financial Report — 2026-11 - Home & Kitchen | 2026-11-28 10:08:43 | Available

--- Developer Information ---
  Name:   Muhammad Wasi Faiz
  GitHub: muhammadwasifaiz
  Email:  m.wasifaizklasson92@gmail.com
```

---

## 8. Test Cases

All 96 automated tests in `tests/` were executed with `python -m pytest -v` and passed (`96 passed`).

### Module 1: Pakistan Trip Planner & Optimizer (`tests/test_trip_*.py`, `tests/test_feasibility_checker.py`)

| # | Scenario | Inputs | Expected Result |
| :--- | :--- | :--- | :--- |
| 1 | Standard trip calculation | Murree, 4 pax, 3D/2N, Standard, Bus | 2 rooms (`ceil(4/3)`), subtotal `79,100`, 10% emergency `7,910`, total `87,010.00` |
| 2 | Zero-night day trip | Murree, 3 pax, 1D/0N, Resort | `required_rooms = 0`, `accommodation_cost = 0.0`, 1-day return itinerary |
| 3 | Exact & PKR ±1 boundaries | `budget = total_cost`, `total_cost - 1`, `total_cost + 1` | `Exactly Within Budget` (0), `Over Budget` (shortage 1.00), `Within Budget` (1.00) |
| 4 | Emergency allowance shortfall | `subtotal <= budget < total_cost` | `Over Budget` with `emergency_triggered_shortage = True` |
| 5 | Over-budget optimization | Hunza, budget `90,000`, 4 pax, 4D/3N | Ranked alternatives returned, every option strictly `total_cost <= 90,000` |
| 6 | Budget below 1-pax minimum | Skardu, budget `1,500`, 2 pax, 2D/1N | `ranked_alternatives == []`, explains minimum required budget |
| 7 | Draft cancel preserves plan | Confirm Murree, modify draft to Hunza, cancel | Confirmed Murree plan and cost breakdown preserved unchanged |
| 8 | Invalid trip parameters | Unknown destination, `nights > days`, `pax = 0`, `budget = -500` | Raises `ValueError` with descriptive error message |

### Module 2: Monthly Budget Manager (`tests/test_budget_manager.py`)

| # | Scenario | Inputs | Expected Result |
| :--- | :--- | :--- | :--- |
| 1 | Invalid monthly budget | `0`, `-100`, `""`, `"abc"` | Raises `ValueError` |
| 2 | Custom & duplicate category | Add `"Solar Maintenance"`, then `"solar maintenance"` | First succeeds; duplicate raises `ValueError` |
| 3 | Over-allocated planned total | Available `80,000`, planned total `90,000` | `is_over_allocated = True`, `unallocated_amount = -10,000.00` |
| 4 | Duplicate & missing expense ID | Reuse `EXP-101`; update/delete `EXP-999` | Duplicate raises `ValueError`; missing raises `KeyError` |
| 5 | Category & overall overspending | Available `100,000`, Grocery `30k/25k`, total `105k` | Flags Grocery (`+5,000.00`) and `is_overall_overspent = True` |
| 6 | Zero savings & empty expenses | Expenses `0` then expenses equal to `100,000` | `100.0%` savings when empty; `0.00` (`0.0%`) when fully spent |

### Validation, Persistence, Web UI & PDF Generation (`tests/test_validators.py`, `tests/test_data_manager.py`, `tests/test_pdf_generator.py`, `tests/test_web_app.py`)

| # | Scenario | Inputs | Expected Result |
| :--- | :--- | :--- | :--- |
| 1 | Invalid numeric & email inputs | `NaN`, `Inf`, `True`, `"bad-email"`, `"2026-13-01"` | `validate_*` functions raise `ValueError` |
| 2 | Missing / corrupted JSON files | Empty file, malformed JSON in `trips.json`/`budgets.json` | Safely initializes empty records and logs load warnings |
| 3 | PDF before confirmation | Unconfirmed `TripPlan` or `Budget` passed to `PDFReportGenerator` | Raises `ValueError` refusing PDF generation |
| 4 | Multi-page PDF & footer check | 12-day confirmed Hunza trip (missing `reports/` dir) | Creates `reports/`, renders 2+ pages with `muhammadwasifaiz`, email, and `Page X of Y` on every page |
| 5 | Duplicate filename protection | Generate `nov_budget` PDF twice | Creates `nov_budget.pdf` and `nov_budget_1.pdf` without overwriting |
| 6 | Live HTTP API & direct PDF download | Confirmed trip/budget via `/api/trip/pdf`, `/api/budget/pdf`, `/api/reports/download` | Returns `400` before confirmation; returns `200` with `application/pdf` & `attachment` header after confirmation |

---

**Author:** Muhammad Wasi Faiz — [GitHub (@muhammadwasifaiz)](https://github.com/muhammad-wasi-faiz)
