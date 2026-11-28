"""Dynamic trip optimization engine that computes strictly feasible alternatives."""

from collections import namedtuple
from itertools import product

from models.destination import Destination
from services.trip_calculator import TripCostBreakdown, TripCostCalculator
from utils.calculations import calculate_percentage, round_pkr

OptimizationAlternative = namedtuple(
    "OptimizationAlternative",
    [
        "strategy",
        "description",
        "destination_name",
        "destination_type",
        "travellers",
        "days",
        "nights",
        "travel_category",
        "transport_preference",
        "accommodation_preference",
        "total_cost",
        "remaining_budget",
        "score",
        "cost_breakdown",
    ],
)


class TripOptimizer:
    """Computes and ranks affordable alternatives when a trip exceeds budget."""

    def __init__(self, calculator: TripCostCalculator | None = None) -> None:
        self._calculator = calculator or TripCostCalculator()

    @staticmethod
    def calculate_budget_increase(breakdown: TripCostBreakdown) -> dict:
        """Compute minimum required budget and additional budget needed."""
        return {
            "current_budget": breakdown.available_budget,
            "minimum_required_budget": breakdown.total_cost,
            "additional_budget_needed": round_pkr(
                max(0.0, breakdown.total_cost - breakdown.available_budget)
            ),
        }

    def _score_alternative(
        self,
        orig_dest: Destination,
        orig_params: dict,
        alt_dest: Destination,
        alt_params: dict,
        breakdown: TripCostBreakdown,
    ) -> float:
        """Score a feasible plan (0-100) by travellers, days, preference match, and margin."""
        orig_travellers = orig_params["travellers"]
        orig_days = orig_params["days"]
        orig_type = orig_params.get("destination_type", "Any")
        budget = breakdown.available_budget

        traveller_score = 25.0 * (alt_params["travellers"] / max(1, orig_travellers))
        days_score = 20.0 * (alt_params["days"] / max(1, orig_days))

        if alt_dest.name == orig_dest.name:
            destination_score = 25.0
        elif orig_type == "Any" or alt_dest.category == orig_type:
            destination_score = 18.0
        else:
            destination_score = 8.0

        margin_ratio = max(0.0, breakdown.remaining_budget / budget) if budget > 0 else 0.0
        affordability_score = 20.0 * min(1.0, margin_ratio + 0.35)

        pref_matches = sum(
            [
                alt_params["travel_category"] == orig_params["travel_category"],
                alt_params["transport_preference"] == orig_params["transport_preference"],
                alt_params["accommodation_preference"] == orig_params["accommodation_preference"],
            ]
        )
        preference_score = 10.0 * (pref_matches / 3.0)

        return round(
            traveller_score
            + days_score
            + destination_score
            + affordability_score
            + preference_score,
            2,
        )

    def _build_alternative(
        self,
        strategy: str,
        description: str,
        orig_dest: Destination,
        orig_params: dict,
        alt_dest: Destination,
        alt_params: dict,
        breakdown: TripCostBreakdown,
    ) -> OptimizationAlternative:
        score = self._score_alternative(orig_dest, orig_params, alt_dest, alt_params, breakdown)
        return OptimizationAlternative(
            strategy=strategy,
            description=description,
            destination_name=alt_dest.name,
            destination_type=alt_dest.category,
            travellers=alt_params["travellers"],
            days=alt_params["days"],
            nights=alt_params["nights"],
            travel_category=alt_params["travel_category"],
            transport_preference=alt_params["transport_preference"],
            accommodation_preference=alt_params["accommodation_preference"],
            total_cost=breakdown.total_cost,
            remaining_budget=breakdown.remaining_budget,
            score=score,
            cost_breakdown=breakdown,
        )

    def find_max_feasible_travellers(
        self,
        destination: Destination,
        trip_params: dict,
        orig_destination: Destination | None = None,
    ) -> OptimizationAlternative | None:
        """Find maximum number of travellers (>=1) that fits within available budget."""
        orig_dest = orig_destination or destination
        for count in range(trip_params["travellers"] - 1, 0, -1):
            breakdown = self._calculator.calculate(
                destination=destination,
                available_budget=trip_params["available_budget"],
                travellers=count,
                days=trip_params["days"],
                nights=trip_params["nights"],
                travel_category=trip_params["travel_category"],
                transport_preference=trip_params["transport_preference"],
                accommodation_preference=trip_params["accommodation_preference"],
            )
            if breakdown.total_cost <= trip_params["available_budget"]:
                alt_params = {**trip_params, "travellers": count}
                return self._build_alternative(
                    strategy="Reduce Travellers",
                    description=f"Reduce travellers to {count} for {destination.name}",
                    orig_dest=orig_dest,
                    orig_params=trip_params,
                    alt_dest=destination,
                    alt_params=alt_params,
                    breakdown=breakdown,
                )
        return None

    def find_feasible_duration(
        self,
        destination: Destination,
        trip_params: dict,
        orig_destination: Destination | None = None,
    ) -> OptimizationAlternative | None:
        """Find longest feasible (days, nights) duration <= current duration within budget."""
        orig_dest = orig_destination or destination
        orig_days = trip_params["days"]
        orig_nights = trip_params["nights"]

        for d in range(orig_days, 0, -1):
            max_n = min(orig_nights if d == orig_days else d, d)
            for n in range(max_n, -1, -1):
                if d == orig_days and n == orig_nights:
                    continue
                breakdown = self._calculator.calculate(
                    destination=destination,
                    available_budget=trip_params["available_budget"],
                    travellers=trip_params["travellers"],
                    days=d,
                    nights=n,
                    travel_category=trip_params["travel_category"],
                    transport_preference=trip_params["transport_preference"],
                    accommodation_preference=trip_params["accommodation_preference"],
                )
                if breakdown.total_cost <= trip_params["available_budget"]:
                    alt_params = {**trip_params, "days": d, "nights": n}
                    return self._build_alternative(
                        strategy="Reduce Duration",
                        description=f"Shorten trip to {d} day(s) / {n} night(s) in {destination.name}",
                        orig_dest=orig_dest,
                        orig_params=trip_params,
                        alt_dest=destination,
                        alt_params=alt_params,
                        breakdown=breakdown,
                    )
        return None

    @staticmethod
    def _resolve_compatible_option(requested: str, supported: tuple[str, ...], order: tuple[str, ...]) -> str:
        if requested in supported:
            return requested
        for option in order:
            if option in supported:
                return option
        return supported[0]

    def find_affordable_destinations(
        self,
        destinations: list[Destination],
        trip_params: dict,
        orig_destination: Destination,
        respect_type: bool = True,
    ) -> list[OptimizationAlternative]:
        """Compare all destinations keeping constraints and return strictly affordable ones."""
        preferred_type = trip_params.get("destination_type", "Any")
        results: list[OptimizationAlternative] = []

        for dest in destinations:
            if dest.name == orig_destination.name:
                continue
            if respect_type and preferred_type != "Any" and dest.category != preferred_type:
                continue

            category = (
                trip_params["travel_category"]
                if trip_params["travel_category"] in dest.supported_travel_categories
                else dest.supported_travel_categories[0]
            )
            transport = self._resolve_compatible_option(
                trip_params["transport_preference"],
                dest.supported_transport_options,
                ("Bus", "Train", "Private Car", "Flight"),
            )
            accommodation = self._resolve_compatible_option(
                trip_params["accommodation_preference"],
                dest.supported_accommodation_options,
                ("Standard Hotel", "Guest House", "Resort"),
            )

            breakdown = self._calculator.calculate(
                destination=dest,
                available_budget=trip_params["available_budget"],
                travellers=trip_params["travellers"],
                days=trip_params["days"],
                nights=trip_params["nights"],
                travel_category=category,
                transport_preference=transport,
                accommodation_preference=accommodation,
            )
            if breakdown.total_cost <= trip_params["available_budget"]:
                alt_params = {
                    **trip_params,
                    "travel_category": category,
                    "transport_preference": transport,
                    "accommodation_preference": accommodation,
                }
                results.append(
                    self._build_alternative(
                        strategy="Change Destination",
                        description=f"Switch destination to {dest.name} ({dest.category})",
                        orig_dest=orig_destination,
                        orig_params=trip_params,
                        alt_dest=dest,
                        alt_params=alt_params,
                        breakdown=breakdown,
                    )
                )

        return sorted(results, key=lambda alt: alt.score, reverse=True)

    def find_adjusted_preference_plans(
        self,
        destination: Destination,
        trip_params: dict,
    ) -> list[OptimizationAlternative]:
        """Evaluate lower-cost category, transport, and accommodation combinations."""
        accom_candidates = (
            (trip_params["accommodation_preference"],)
            if trip_params["nights"] == 0
            else destination.supported_accommodation_options
        )
        feasible: list[OptimizationAlternative] = []

        for cat, trans, accom in product(
            destination.supported_travel_categories,
            destination.supported_transport_options,
            accom_candidates,
        ):
            if (
                cat == trip_params["travel_category"]
                and trans == trip_params["transport_preference"]
                and accom == trip_params["accommodation_preference"]
            ):
                continue

            breakdown = self._calculator.calculate(
                destination=destination,
                available_budget=trip_params["available_budget"],
                travellers=trip_params["travellers"],
                days=trip_params["days"],
                nights=trip_params["nights"],
                travel_category=cat,
                transport_preference=trans,
                accommodation_preference=accom,
            )
            if breakdown.total_cost <= trip_params["available_budget"]:
                alt_params = {
                    **trip_params,
                    "travel_category": cat,
                    "transport_preference": trans,
                    "accommodation_preference": accom,
                }
                feasible.append(
                    self._build_alternative(
                        strategy="Adjust Preferences",
                        description=f"{destination.name} with {cat}, {trans}, {accom}",
                        orig_dest=destination,
                        orig_params=trip_params,
                        alt_dest=destination,
                        alt_params=alt_params,
                        breakdown=breakdown,
                    )
                )

        return sorted(feasible, key=lambda alt: alt.score, reverse=True)

    def optimize(
        self,
        destinations: list[Destination],
        current_destination: Destination,
        trip_params: dict,
        current_breakdown: TripCostBreakdown,
    ) -> dict:
        """Run all optimization strategies and return ranked strictly feasible alternatives."""
        budget_increase = self.calculate_budget_increase(current_breakdown)

        if current_breakdown.total_cost <= trip_params["available_budget"]:
            return {
                "is_over_budget": False,
                "budget_increase": budget_increase,
                "reduce_travellers": None,
                "reduce_duration": None,
                "alternative_destinations": [],
                "adjusted_preferences": [],
                "ranked_alternatives": [],
                "minimum_cheapest_plan_cost": current_breakdown.total_cost,
                "summary_message": "Current plan is already within budget.",
            }

        traveller_alt = self.find_max_feasible_travellers(current_destination, trip_params)
        duration_alt = self.find_feasible_duration(current_destination, trip_params)

        dest_alts = self.find_affordable_destinations(
            destinations, trip_params, current_destination, respect_type=True
        )
        if not dest_alts and trip_params.get("destination_type", "Any") != "Any":
            dest_alts = self.find_affordable_destinations(
                destinations, trip_params, current_destination, respect_type=False
            )

        pref_alts = self.find_adjusted_preference_plans(current_destination, trip_params)

        combined: list[OptimizationAlternative] = []
        for candidate in [traveller_alt, duration_alt, *dest_alts, *pref_alts]:
            if candidate is not None and candidate.total_cost <= trip_params["available_budget"]:
                combined.append(candidate)

        seen_keys: set[tuple] = set()
        unique_ranked: list[OptimizationAlternative] = []
        for alt in sorted(combined, key=lambda item: item.score, reverse=True):
            key = (
                alt.destination_name,
                alt.travellers,
                alt.days,
                alt.nights,
                alt.travel_category,
                alt.transport_preference,
                alt.accommodation_preference,
            )
            if key not in seen_keys:
                seen_keys.add(key)
                unique_ranked.append(alt)

        cheapest_single_day = min(
            self._calculator.calculate(
                destination=dest,
                available_budget=trip_params["available_budget"],
                travellers=1,
                days=1,
                nights=0,
                travel_category="Budget" if "Budget" in dest.supported_travel_categories else dest.supported_travel_categories[0],
                transport_preference=self._resolve_compatible_option(
                    "Bus", dest.supported_transport_options, ("Bus", "Train", "Private Car", "Flight")
                ),
                accommodation_preference=dest.supported_accommodation_options[0],
            ).total_cost
            for dest in destinations
        ) if destinations else 0.0

        if unique_ranked:
            summary = (
                f"Found {len(unique_ranked)} feasible alternative(s) within "
                f"PKR {trip_params['available_budget']:,.2f}. "
                f"Budget coverage of current plan: "
                f"{calculate_percentage(trip_params['available_budget'], current_breakdown.total_cost):.1f}%."
            )
        else:
            summary = (
                "No destination or adjustment fits your current budget for the requested trip. "
                f"Increase budget to at least PKR {budget_increase['minimum_required_budget']:,.2f} "
                f"(or PKR {cheapest_single_day:,.2f} for the lowest-cost 1-person day trip)."
            )

        return {
            "is_over_budget": True,
            "budget_increase": budget_increase,
            "reduce_travellers": traveller_alt,
            "reduce_duration": duration_alt,
            "alternative_destinations": dest_alts,
            "adjusted_preferences": pref_alts,
            "ranked_alternatives": unique_ranked,
            "minimum_cheapest_plan_cost": cheapest_single_day,
            "summary_message": summary,
        }
