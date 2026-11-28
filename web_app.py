"""Live local web server for Smart Life Planner with direct PDF downloads."""

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlparse

from pdf.pdf_generator import PDFGenerationError, PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.report_generator import ReportGenerator
from services.trip_planner import TripPlanner
from utils.data_manager import DataCorruptedError, DataManager
from utils.validators import (
    MAX_TRAVELLERS,
    MAX_TRIP_DAYS,
    VALID_ACCOMMODATION_OPTIONS,
    VALID_BUDGET_TYPES,
    VALID_DESTINATION_TYPES,
    VALID_TRANSPORT_OPTIONS,
    VALID_TRAVEL_CATEGORIES,
)

WEB_INDEX_PATH = Path(__file__).resolve().parent / "web" / "index.html"


class SmartLifeWebContext:
    """Thread-safe application state wrapping TripPlanner, BudgetManager, and PDF generator."""

    def __init__(self, base_dir: str | Path | None = None) -> None:
        self.lock = threading.Lock()
        self.data_manager = DataManager(base_dir=base_dir)
        self.data_manager.ensure_directories()
        self.trip_planner = TripPlanner(data_manager=self.data_manager)
        self.budget_manager = MonthlyBudgetManager(data_manager=self.data_manager)
        self.report_generator = ReportGenerator(data_manager=self.data_manager)
        self.pdf_generator = PDFReportGenerator(
            data_manager=self.data_manager,
            report_generator=self.report_generator,
        )

    def _serialize_trip_evaluation(self, plan) -> dict | None:
        if plan is None:
            return None
        dest = self.trip_planner.get_destination(plan.destination_name)
        params = {
            "available_budget": plan.available_budget,
            "travellers": plan.travellers,
            "days": plan.days,
            "nights": plan.nights,
            "travel_category": plan.travel_category,
            "transport_preference": plan.transport_preference,
            "accommodation_preference": plan.accommodation_preference,
            "destination_type": plan.destination_type,
        }
        calc_params = {k: v for k, v in params.items() if k != "destination_type"}
        breakdown = self.trip_planner._calculator.calculate(destination=dest, **calc_params)
        feasibility = self.trip_planner._feasibility_checker.evaluate(breakdown)
        optimization = (
            self.trip_planner.get_optimization_report(plan)
            if not feasibility["is_feasible"]
            else None
        )
        if optimization is not None:
            optimization = {
                "is_over_budget": optimization["is_over_budget"],
                "budget_increase": optimization["budget_increase"],
                "minimum_cheapest_plan_cost": optimization["minimum_cheapest_plan_cost"],
                "summary_message": optimization["summary_message"],
                "ranked_alternatives": [
                    {
                        "index": idx,
                        "strategy": alt.strategy,
                        "description": alt.description,
                        "destination_name": alt.destination_name,
                        "destination_type": alt.destination_type,
                        "travellers": alt.travellers,
                        "days": alt.days,
                        "nights": alt.nights,
                        "travel_category": alt.travel_category,
                        "transport_preference": alt.transport_preference,
                        "accommodation_preference": alt.accommodation_preference,
                        "total_cost": alt.total_cost,
                        "remaining_budget": alt.remaining_budget,
                        "score": alt.score,
                    }
                    for idx, alt in enumerate(optimization["ranked_alternatives"])
                ],
            }
        return {
            "plan": plan.to_dict(),
            "feasibility": feasibility,
            "optimization": optimization,
        }

    def _serialize_budget(self, budget) -> dict | None:
        if budget is None:
            return None
        summary = self.budget_manager.calculate_summary(budget)
        return {
            "budget": budget.to_dict(),
            "summary": {
                "budget_id": summary.budget_id,
                "month": summary.month,
                "budget_type": summary.budget_type,
                "total_available": summary.total_available,
                "total_planned": summary.total_planned,
                "total_actual": summary.total_actual,
                "remaining_balance": summary.remaining_balance,
                "unallocated_amount": summary.unallocated_amount,
                "savings": summary.savings,
                "savings_percentage": summary.savings_percentage,
                "is_overall_overspent": summary.is_overall_overspent,
                "is_over_allocated": summary.is_over_allocated,
                "overspending_categories": [
                    item._asdict() for item in summary.overspending_categories
                ],
                "category_breakdowns": [item._asdict() for item in summary.category_breakdowns],
            },
        }

    def get_state_payload(self) -> dict:
        with self.lock:
            current_trip = self.trip_planner.draft_plan or self.trip_planner.active_plan
            try:
                developer = self.report_generator.get_developer_info()
                developer_error = None
            except (FileNotFoundError, DataCorruptedError, ValueError) as exc:
                developer = None
                developer_error = str(exc)

            reports = []
            reports_dir = self.data_manager.reports_dir.resolve()
            for rep in self.report_generator.list_previous_reports():
                item = dict(rep)
                try:
                    p = Path(rep.get("file_path", "")).resolve()
                    item["exists"] = p.exists() and p.is_file() and (reports_dir in p.parents)
                except OSError:
                    item["exists"] = False
                reports.append(item)

            return {
                "constants": {
                    "max_travellers": MAX_TRAVELLERS,
                    "max_trip_days": MAX_TRIP_DAYS,
                    "travel_categories": list(VALID_TRAVEL_CATEGORIES),
                    "destination_types": list(VALID_DESTINATION_TYPES),
                    "transport_options": list(VALID_TRANSPORT_OPTIONS),
                    "accommodation_options": list(VALID_ACCOMMODATION_OPTIONS),
                    "budget_types": list(VALID_BUDGET_TYPES),
                },
                "disclaimer": self.trip_planner.disclaimer,
                "destinations": [d.to_dict() for d in self.trip_planner.destinations],
                "trip": {
                    "has_draft": self.trip_planner.draft_plan is not None,
                    "has_confirmed_active": self.trip_planner.active_plan is not None
                    and self.trip_planner.draft_plan is None,
                    "current": self._serialize_trip_evaluation(current_trip),
                    "confirmed_trips": [t.to_dict() for t in self.trip_planner.confirmed_trips],
                },
                "budget": {
                    "current": self._serialize_budget(self.budget_manager.active_budget),
                    "saved_budgets": [
                        {
                            "budget_id": b.budget_id,
                            "month": b.month,
                            "budget_type": b.budget_type,
                            "total_available": b.total_available,
                            "confirmed": b.is_confirmed,
                            "expense_count": len(b.expenses),
                        }
                        for b in self.budget_manager.budgets
                    ],
                },
                "reports": list(reversed(reports)),
                "developer": developer,
                "developer_error": developer_error,
            }


def _make_handler(context: SmartLifeWebContext):
    class SmartLifeRequestHandler(BaseHTTPRequestHandler):
        server_version = "SmartLifePlannerHTTP/1.0"

        def log_message(self, format: str, *args) -> None:
            return

        def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_pdf(self, pdf_path: Path) -> None:
            data = pdf_path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'attachment; filename="{pdf_path.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(length) if length > 0 else b"{}"
            if not raw.strip():
                return {}
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Request JSON payload must be an object.")
            return data

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path in ("/", "/index.html"):
                if not WEB_INDEX_PATH.exists():
                    self._send_json({"ok": False, "error": "Web UI template missing."}, 500)
                    return
                html_bytes = WEB_INDEX_PATH.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return

            if path == "/api/state":
                self._send_json({"ok": True, "state": context.get_state_payload()})
                return

            if path == "/api/trip/pdf":
                try:
                    with context.lock:
                        if context.trip_planner.draft_plan is not None:
                            raise ValueError(
                                "Confirm or cancel your draft trip modifications before downloading the PDF."
                            )
                        plan = context.trip_planner.active_plan
                        if plan is None:
                            raise ValueError("No confirmed trip plan is currently active.")
                        pdf_path = context.pdf_generator.generate_trip_pdf(
                            plan=plan,
                            disclaimer=context.trip_planner.disclaimer,
                        )
                    self._send_pdf(pdf_path)
                except (ValueError, FileNotFoundError, DataCorruptedError, PDFGenerationError) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/budget/pdf":
                try:
                    with context.lock:
                        budget = context.budget_manager.active_budget
                        if budget is None:
                            raise ValueError("Create or load a monthly budget first.")
                        if not budget.is_confirmed:
                            raise ValueError(
                                "Confirm the monthly budget before downloading the PDF report."
                            )
                        summary = context.budget_manager.calculate_summary(budget)
                        pdf_path = context.pdf_generator.generate_budget_pdf(budget, summary)
                    self._send_pdf(pdf_path)
                except (ValueError, FileNotFoundError, DataCorruptedError, PDFGenerationError) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/reports/download":
                report_id = (query.get("report_id") or [""])[0].strip()
                if not report_id:
                    self._send_json({"ok": False, "error": "Missing report_id parameter."}, 400)
                    return
                with context.lock:
                    reports = context.report_generator.list_previous_reports()
                    matched = next((r for r in reports if r.get("report_id") == report_id), None)
                    if matched is None:
                        self._send_json({"ok": False, "error": "Report not found."}, 404)
                        return
                    reports_dir = context.data_manager.reports_dir.resolve()
                    target = Path(matched.get("file_path", "")).resolve()
                    if reports_dir not in target.parents or not target.exists() or not target.is_file():
                        self._send_json({"ok": False, "error": "PDF file is unavailable on disk."}, 404)
                        return
                self._send_pdf(target)
                return

            self._send_json({"ok": False, "error": "Endpoint not found."}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                body = self._read_json_body()
            except (json.JSONDecodeError, ValueError) as exc:
                self._send_json({"ok": False, "error": f"Invalid JSON body: {exc}"}, 400)
                return

            try:
                with context.lock:
                    message = self._dispatch_post(path, body)
                self._send_json(
                    {"ok": True, "message": message, "state": context.get_state_payload()}
                )
            except (ValueError, KeyError, FileNotFoundError, DataCorruptedError) as exc:
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)

        def _dispatch_post(self, path: str, body: dict) -> str:
            tp = context.trip_planner
            bm = context.budget_manager

            if path == "/api/trip/create":
                tp.create_trip_plan(
                    available_budget=body.get("available_budget"),
                    travellers=body.get("travellers"),
                    destination_name=body.get("destination_name", ""),
                    departure_city=body.get("departure_city", ""),
                    days=body.get("days"),
                    nights=body.get("nights"),
                    travel_category=body.get("travel_category", "Standard"),
                    transport_preference=body.get("transport_preference", "Bus"),
                    accommodation_preference=body.get("accommodation_preference", "Standard Hotel"),
                    destination_type=body.get("destination_type", "Any"),
                )
                return "Trip draft calculated. Review feasibility and confirm to save or export PDF."

            if path == "/api/trip/modify":
                allowed = (
                    "available_budget",
                    "travellers",
                    "destination_name",
                    "departure_city",
                    "days",
                    "nights",
                    "travel_category",
                    "transport_preference",
                    "accommodation_preference",
                    "destination_type",
                )
                updates = {k: body[k] for k in allowed if k in body and body[k] not in (None, "")}
                tp.modify_draft(**updates)
                return "Draft trip recalculated. Confirm to save changes or Cancel to revert."

            if path == "/api/trip/apply-alternative":
                idx = body.get("index")
                if not isinstance(idx, int):
                    raise ValueError("Alternative index must be an integer.")
                opt = tp.get_optimization_report()
                alts = opt["ranked_alternatives"]
                if idx < 0 or idx >= len(alts):
                    raise ValueError("Selected optimization alternative is out of range.")
                tp.apply_alternative(alts[idx])
                return f"Applied alternative ({alts[idx].strategy}) to draft. Review and confirm."

            if path == "/api/trip/confirm":
                confirmed = tp.confirm_draft()
                return f"Trip {confirmed.trip_id} confirmed and saved."

            if path == "/api/trip/cancel":
                tp.cancel_draft()
                return "Draft changes cancelled; previous confirmed plan preserved."

            if path == "/api/trip/select":
                loaded = tp.select_saved_trip(body.get("trip_id", ""))
                return f"Loaded confirmed trip {loaded.trip_id}."

            if path == "/api/budget/create":
                created = bm.create_budget(
                    month=body.get("month", ""),
                    budget_type=body.get("budget_type", ""),
                    total_available=body.get("total_available"),
                )
                return f"Created {created.budget_type} budget {created.budget_id} for {created.month}."

            if path == "/api/budget/select":
                loaded = bm.select_budget(body.get("budget_id", ""))
                return f"Loaded monthly budget {loaded.budget_id} ({loaded.month})."

            if path == "/api/budget/category/add":
                added = bm.add_category(
                    category_name=body.get("category_name", ""),
                    planned_amount=body.get("planned_amount", 0),
                )
                return f"Added category '{added}'."

            if path == "/api/budget/category/planned":
                cat = body.get("category_name", "")
                bm.set_planned_amount(cat, body.get("planned_amount"))
                return f"Updated planned amount for '{cat}'."

            if path == "/api/budget/category/rename":
                updated = bm.update_category(
                    old_name=body.get("old_name", ""),
                    new_name=body.get("new_name", ""),
                )
                return f"Renamed category to '{updated}'."

            if path == "/api/budget/category/remove":
                cat = body.get("category_name", "")
                bm.remove_category(cat)
                return f"Removed category '{cat}'."

            if path == "/api/budget/expense/add":
                exp = bm.record_expense(
                    category=body.get("category", ""),
                    amount=body.get("amount"),
                    description=body.get("description", ""),
                    date=body.get("date", ""),
                    expense_id=body.get("expense_id") or None,
                )
                return f"Recorded expense {exp.expense_id}."

            if path == "/api/budget/expense/update":
                exp = bm.update_expense(
                    expense_id=body.get("expense_id", ""),
                    category=body.get("category") or None,
                    amount=body.get("amount") if body.get("amount") not in (None, "") else None,
                    description=body.get("description") or None,
                    date=body.get("date") or None,
                )
                return f"Updated expense {exp.expense_id}."

            if path == "/api/budget/expense/delete":
                removed = bm.delete_expense(body.get("expense_id", ""))
                return f"Deleted expense {removed.expense_id}."

            if path == "/api/budget/confirm":
                confirmed = bm.confirm_budget()
                return f"Monthly budget {confirmed.budget_id} ({confirmed.month}) confirmed."

            raise KeyError(f"Unknown endpoint: {path}")

    return SmartLifeRequestHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    base_dir: str | Path | None = None,
) -> tuple[ThreadingHTTPServer, SmartLifeWebContext]:
    """Create and return a configured ThreadingHTTPServer and SmartLifeWebContext."""
    context = SmartLifeWebContext(base_dir=base_dir)
    server = ThreadingHTTPServer((host, port), _make_handler(context))
    return server, context


def run_web_server(host: str = "127.0.0.1", port: int = 8000, base_dir: str | Path | None = None) -> None:
    """Start the Smart Life Planner live web server."""
    server, _ = create_server(host=host, port=port, base_dir=base_dir)
    actual_port = server.server_address[1]
    print(f"Smart Life Planner Live Web UI running at http://{host}:{actual_port}")
    print("Press Ctrl+C to stop the server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWeb server stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Smart Life Planner Live Web UI")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port number (default: 8000)")
    args = parser.parse_args()
    run_web_server(host=args.host, port=args.port)
