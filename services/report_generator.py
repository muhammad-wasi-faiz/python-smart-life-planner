"""Structured report generation service shared across console and PDF outputs."""

from datetime import datetime
import uuid

from models.budget import Budget
from models.trip import TripPlan
from services.budget_manager import BudgetSummary
from utils.calculations import format_pkr
from utils.data_manager import DataManager


class BaseReportGenerator:
    """Base report generator providing report IDs, metadata, and developer configuration."""

    def __init__(self, data_manager: DataManager | None = None) -> None:
        self._data_manager = data_manager or DataManager()

    @property
    def data_manager(self) -> DataManager:
        return self._data_manager

    @staticmethod
    def generate_report_id(prefix: str = "SLP") -> str:
        """Generate a unique report identifier."""
        stamp = datetime.now().strftime("%Y%m%d")
        token = uuid.uuid4().hex[:6].upper()
        return f"{prefix}-{stamp}-{token}"

    @staticmethod
    def current_timestamp() -> str:
        """Return formatted report generation timestamp."""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def get_developer_info(self) -> dict:
        """Load and validate developer configuration for report footers."""
        return self._data_manager.load_developer_config()

    def list_previous_reports(self) -> list[dict]:
        """Return saved report metadata references."""
        return self._data_manager.load_reports_index()


class ReportGenerator(BaseReportGenerator):
    """Generates validated structured report payloads and text summaries."""

    def build_trip_report_data(
        self,
        plan: TripPlan,
        disclaimer: str = "",
        require_confirmed: bool = True,
    ) -> dict:
        """Prepare structured trip report data after verifying confirmation and cost data."""
        if not isinstance(plan, TripPlan):
            raise ValueError("Invalid trip plan object provided for report generation.")
        if require_confirmed and not plan.is_confirmed:
            raise ValueError("Trip plan must be confirmed before generating a final report or PDF.")
        breakdown = plan.cost_breakdown
        required_cost_keys = (
            "transportation_cost",
            "accommodation_cost",
            "food_cost",
            "activities_cost",
            "misc_cost",
            "emergency_allowance",
            "total_cost",
            "cost_per_person",
            "remaining_budget",
            "shortage",
        )
        if not breakdown or any(key not in breakdown for key in required_cost_keys):
            raise ValueError("Trip plan cost breakdown is missing or incomplete.")

        developer = self.get_developer_info()
        return {
            "report_type": "trip",
            "report_id": self.generate_report_id("SLP-TRIP"),
            "generated_at": self.current_timestamp(),
            "trip_id": plan.trip_id,
            "destination": plan.destination_name,
            "destination_type": plan.destination_type,
            "departure_city": plan.departure_city,
            "travellers": plan.travellers,
            "days": plan.days,
            "nights": plan.nights,
            "travel_category": plan.travel_category,
            "transport_preference": plan.transport_preference,
            "accommodation_preference": plan.accommodation_preference,
            "available_budget": plan.available_budget,
            "feasibility_status": plan.feasibility_status,
            "cost_breakdown": dict(breakdown),
            "itinerary": list(plan.itinerary),
            "disclaimer": disclaimer
            or "Costs are estimated averages in PKR for planning purposes, not guaranteed market prices.",
            "developer": developer,
        }

    def build_budget_report_data(
        self,
        budget: Budget,
        summary: BudgetSummary,
        require_confirmed: bool = True,
    ) -> dict:
        """Prepare structured monthly budget report data after confirmation verification."""
        if not isinstance(budget, Budget):
            raise ValueError("Invalid budget object provided for report generation.")
        if not isinstance(summary, BudgetSummary):
            raise ValueError("Invalid budget summary provided for report generation.")
        if require_confirmed and not budget.is_confirmed:
            raise ValueError(
                "Monthly budget must be confirmed before generating a final report or PDF."
            )

        developer = self.get_developer_info()
        return {
            "report_type": "budget",
            "report_id": self.generate_report_id("SLP-BUD"),
            "generated_at": self.current_timestamp(),
            "budget_id": budget.budget_id,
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
            "overspending_categories": [item._asdict() for item in summary.overspending_categories],
            "category_breakdowns": [item._asdict() for item in summary.category_breakdowns],
            "expenses": [exp.to_dict() for exp in budget.expenses],
            "developer": developer,
        }

    @staticmethod
    def format_trip_summary_text(report_data: dict) -> str:
        """Render a readable console summary for a trip report."""
        cb = report_data["cost_breakdown"]
        lines = [
            f"=== Smart Life Planner | Pakistan Trip Report ({report_data['report_id']}) ===",
            f"Destination: {report_data['destination']} ({report_data['destination_type']})",
            f"Departure City: {report_data['departure_city']} | Travellers: {report_data['travellers']}",
            f"Duration: {report_data['days']} Day(s), {report_data['nights']} Night(s)",
            f"Category: {report_data['travel_category']} | Transport: {report_data['transport_preference']} | Stay: {report_data['accommodation_preference']}",
            f"Status: {report_data['feasibility_status']}",
            "--- Cost Breakdown ---",
            f"Transportation:      {format_pkr(cb['transportation_cost'])}",
            f"Accommodation:       {format_pkr(cb['accommodation_cost'])} ({cb.get('required_rooms', 0)} room(s))",
            f"Food:                {format_pkr(cb['food_cost'])}",
            f"Activities:          {format_pkr(cb['activities_cost'])}",
            f"Miscellaneous:       {format_pkr(cb['misc_cost'])}",
            f"Emergency Allowance: {format_pkr(cb['emergency_allowance'])}",
            f"Total Cost:          {format_pkr(cb['total_cost'])} (Per Person: {format_pkr(cb['cost_per_person'])})",
            f"Available Budget:    {format_pkr(report_data['available_budget'])}",
        ]
        if cb["shortage"] > 0:
            lines.append(f"Budget Shortage:     {format_pkr(cb['shortage'])}")
        else:
            lines.append(f"Remaining Balance:   {format_pkr(cb['remaining_budget'])}")
        return "\n".join(lines)

    @staticmethod
    def format_budget_summary_text(report_data: dict) -> str:
        """Render a readable console summary for a monthly budget report."""
        lines = [
            f"=== Smart Life Planner | Monthly Financial Report ({report_data['report_id']}) ===",
            f"Month: {report_data['month']} | Type: {report_data['budget_type']}",
            f"Total Available:   {format_pkr(report_data['total_available'])}",
            f"Total Planned:     {format_pkr(report_data['total_planned'])}",
            f"Total Actual:      {format_pkr(report_data['total_actual'])}",
            f"Remaining Balance: {format_pkr(report_data['remaining_balance'])}",
            f"Unallocated:       {format_pkr(report_data['unallocated_amount'])}",
            f"Savings:           {format_pkr(report_data['savings'])} ({report_data['savings_percentage']:.2f}%)",
        ]
        if report_data["overspending_categories"]:
            overspent = ", ".join(
                f"{item['category']} (+{format_pkr(item['overspent_amount'])})"
                for item in report_data["overspending_categories"]
            )
            lines.append(f"Overspending Categories: {overspent}")
        else:
            lines.append("Overspending Categories: None")
        return "\n".join(lines)
