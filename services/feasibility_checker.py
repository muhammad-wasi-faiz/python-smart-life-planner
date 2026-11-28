"""Trip budget feasibility classification and shortage analysis."""

from services.trip_calculator import TripCostBreakdown
from utils.calculations import format_pkr, round_pkr


class TripFeasibilityChecker:
    """Classifies trip affordability and explains any budget shortfall."""

    STATUS_WITHIN_BUDGET = "Within Budget"
    STATUS_EXACTLY_WITHIN_BUDGET = "Exactly Within Budget"
    STATUS_OVER_BUDGET = "Over Budget"

    def evaluate(self, breakdown: TripCostBreakdown) -> dict:
        """Classify feasibility and generate a structured affordability explanation."""
        budget = round_pkr(breakdown.available_budget)
        total = round_pkr(breakdown.total_cost)
        subtotal = round_pkr(breakdown.subtotal_cost)
        remaining = round_pkr(budget - total)
        shortage = round_pkr(max(0.0, total - budget))

        if remaining > 0:
            status = self.STATUS_WITHIN_BUDGET
            is_feasible = True
            message = f"Trip is feasible with {format_pkr(remaining)} remaining."
        elif remaining == 0:
            status = self.STATUS_EXACTLY_WITHIN_BUDGET
            is_feasible = True
            message = "Trip matches your available budget down to the last rupee (PKR 0.00 remaining)."
        else:
            status = self.STATUS_OVER_BUDGET
            is_feasible = False
            message = (
                f"Trip exceeds your available budget by {format_pkr(shortage)} "
                f"(Total: {format_pkr(total)} vs Budget: {format_pkr(budget)})."
            )

        emergency_triggered_shortage = bool(
            not is_feasible and subtotal <= budget < total
        )

        cost_components = {
            "Transportation": breakdown.transportation_cost,
            "Accommodation": breakdown.accommodation_cost,
            "Food": breakdown.food_cost,
            "Activities": breakdown.activities_cost,
            "Miscellaneous": breakdown.misc_cost,
            "Emergency Allowance": breakdown.emergency_allowance,
        }
        sorted_drivers = sorted(cost_components.items(), key=lambda item: item[1], reverse=True)
        top_drivers = [
            {"component": name, "amount": amount}
            for name, amount in sorted_drivers
            if amount > 0
        ][:3]

        explanation_notes: list[str] = []
        if not is_feasible:
            if emergency_triggered_shortage:
                explanation_notes.append(
                    f"Base expenses ({format_pkr(subtotal)}) fit within your budget, "
                    f"but the {int(breakdown.emergency_allowance_rate * 100)}% emergency allowance "
                    f"({format_pkr(breakdown.emergency_allowance)}) pushes the total over budget."
                )
            if top_drivers:
                drivers_text = ", ".join(
                    f"{d['component']} ({format_pkr(d['amount'])})" for d in top_drivers
                )
                explanation_notes.append(f"Primary cost drivers: {drivers_text}.")

        return {
            "status": status,
            "is_feasible": is_feasible,
            "available_budget": budget,
            "total_cost": total,
            "remaining_budget": remaining,
            "shortage": shortage,
            "emergency_triggered_shortage": emergency_triggered_shortage,
            "top_cost_drivers": top_drivers,
            "message": message,
            "explanation_notes": explanation_notes,
        }
