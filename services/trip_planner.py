"""Main orchestrator service for Pakistan Trip Planner workflow."""

from collections import defaultdict, deque

from models.destination import Destination
from models.trip import TripPlan
from services.feasibility_checker import TripFeasibilityChecker
from services.trip_calculator import TripCostCalculator
from services.trip_optimizer import OptimizationAlternative, TripOptimizer
from utils.data_manager import DataManager
from utils.validators import (
    VALID_DESTINATION_TYPES,
    validate_choice,
)


class TripPlanner:
    """Manages destinations, trip evaluation, dynamic draft modifications, and persistence."""

    def __init__(
        self,
        data_manager: DataManager | None = None,
        calculator: TripCostCalculator | None = None,
        feasibility_checker: TripFeasibilityChecker | None = None,
        optimizer: TripOptimizer | None = None,
    ) -> None:
        self._data_manager = data_manager or DataManager()
        self._calculator = calculator or TripCostCalculator()
        self._feasibility_checker = feasibility_checker or TripFeasibilityChecker()
        self._optimizer = optimizer or TripOptimizer(self._calculator)

        self._destinations: list[Destination] = []
        self._destinations_by_name: dict[str, Destination] = {}
        self._destinations_by_category: defaultdict[str, list[Destination]] = defaultdict(list)
        self._disclaimer: str = ""

        self._confirmed_trips: list[TripPlan] = []
        self._active_plan: TripPlan | None = None
        self._draft_plan: TripPlan | None = None
        self._load_warnings: list[str] = []
        self._activity_log: deque[str] = deque(maxlen=50)

        self.reload_data()

    @property
    def destinations(self) -> list[Destination]:
        return list(self._destinations)

    @property
    def disclaimer(self) -> str:
        return self._disclaimer

    @property
    def confirmed_trips(self) -> list[TripPlan]:
        return list(self._confirmed_trips)

    @property
    def active_plan(self) -> TripPlan | None:
        return self._active_plan

    @property
    def draft_plan(self) -> TripPlan | None:
        return self._draft_plan

    @property
    def load_warnings(self) -> list[str]:
        return list(self._load_warnings)

    @property
    def activity_log(self) -> list[str]:
        return list(self._activity_log)

    def reload_data(self) -> None:
        """Load destinations and persisted confirmed trips safely."""
        self._load_warnings.clear()
        raw_dests, disclaimer = self._data_manager.load_destinations_raw(raise_on_corrupt=False)
        self._disclaimer = disclaimer
        self._destinations = []
        self._destinations_by_name = {}
        self._destinations_by_category = defaultdict(list)

        for entry in raw_dests:
            try:
                dest = Destination.from_dict(entry)
                self._destinations.append(dest)
                self._destinations_by_name[dest.name.lower()] = dest
                self._destinations_by_category[dest.category].append(dest)
            except ValueError as exc:
                self._load_warnings.append(f"Skipped invalid destination entry: {exc}")

        raw_trips, trip_warnings = self._data_manager.load_trips_raw()
        self._load_warnings.extend(trip_warnings)
        self._confirmed_trips = []
        for record in raw_trips:
            try:
                self._confirmed_trips.append(TripPlan.from_dict(record))
            except (KeyError, ValueError, TypeError) as exc:
                self._load_warnings.append(f"Skipped corrupted saved trip record: {exc}")

    def get_destination(self, name: str) -> Destination:
        """Find a destination by name (case-insensitive) or raise ValueError."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Destination name cannot be empty.")
        dest = self._destinations_by_name.get(name.strip().lower())
        if dest is None:
            available = ", ".join(d.name for d in self._destinations)
            raise ValueError(f"Unknown destination '{name}'. Available: {available}.")
        return dest

    def filter_destinations(self, destination_type: str = "Any") -> list[Destination]:
        """Return destinations filtered by category using defaultdict index."""
        chosen_type = validate_choice(
            destination_type, VALID_DESTINATION_TYPES, "Destination type"
        )
        if chosen_type == "Any":
            return list(self._destinations)
        return list(self._destinations_by_category.get(chosen_type, []))

    @staticmethod
    def generate_itinerary(
        destination: Destination,
        departure_city: str,
        days: int,
        nights: int,
        transport_preference: str,
        accommodation_preference: str,
    ) -> list[dict]:
        """Generate a day-wise itinerary adapted to days, nights, and destination highlights."""
        highlights = list(destination.highlights) or [
            f"Local sightseeing tour in {destination.name}",
            f"Explore cultural bazaar and local cuisine in {destination.name}",
        ]
        itinerary: list[dict] = []

        if days == 1 and nights == 0:
            itinerary.append(
                {
                    "day": 1,
                    "title": f"Day Trip: {departure_city} to {destination.name} and Return",
                    "activities": [
                        f"Early morning departure from {departure_city} via {transport_preference}.",
                        f"Sightseeing highlight: {highlights[0]}.",
                        f"Afternoon exploration: {highlights[1] if len(highlights) > 1 else 'local viewpoint walk'}.",
                        f"Evening return journey to {departure_city} (no overnight accommodation).",
                    ],
                    "stay": "None (Zero-Night Day Trip)",
                }
            )
            return itinerary

        highlight_idx = 0
        for day_num in range(1, days + 1):
            stay_text = (
                f"Overnight stay at {accommodation_preference} in {destination.name}"
                if day_num <= nights
                else f"Return journey to {departure_city} (no hotel stay)"
            )
            if day_num == 1:
                spot = highlights[highlight_idx % len(highlights)]
                highlight_idx += 1
                itinerary.append(
                    {
                        "day": 1,
                        "title": f"Departure from {departure_city} & Arrival in {destination.name}",
                        "activities": [
                            f"Depart {departure_city} via {transport_preference}.",
                            f"Arrive in {destination.name} ({destination.region}).",
                            f"Check-in at {accommodation_preference}." if nights > 0 else "Freshen up and lunch stop.",
                            f"Evening visit: {spot}.",
                        ],
                        "stay": stay_text,
                    }
                )
            elif day_num == days:
                spot = highlights[highlight_idx % len(highlights)]
                itinerary.append(
                    {
                        "day": day_num,
                        "title": f"Final Sightseeing & Return to {departure_city}",
                        "activities": [
                            f"Breakfast and morning excursion: {spot}.",
                            "Check-out and souvenir shopping." if nights > 0 else "Wrap up local tour.",
                            f"Depart {destination.name} via {transport_preference} back to {departure_city}.",
                        ],
                        "stay": stay_text,
                    }
                )
            else:
                spot_a = highlights[highlight_idx % len(highlights)]
                spot_b = highlights[(highlight_idx + 1) % len(highlights)]
                highlight_idx += 2
                itinerary.append(
                    {
                        "day": day_num,
                        "title": f"Full-Day Exploration of {destination.name}",
                        "activities": [
                            f"Morning tour: {spot_a}.",
                            "Lunch at local restaurant featuring regional cuisine.",
                            f"Afternoon activity: {spot_b}.",
                        ],
                        "stay": stay_text,
                    }
                )

        return itinerary

    def _evaluate_plan(self, plan: TripPlan) -> dict:
        """Run cost calculation, feasibility evaluation, and itinerary generation on a plan."""
        dest = self.get_destination(plan.destination_name)
        breakdown = self._calculator.calculate(
            destination=dest,
            available_budget=plan.available_budget,
            travellers=plan.travellers,
            days=plan.days,
            nights=plan.nights,
            travel_category=plan.travel_category,
            transport_preference=plan.transport_preference,
            accommodation_preference=plan.accommodation_preference,
        )
        feasibility = self._feasibility_checker.evaluate(breakdown)
        itinerary = self.generate_itinerary(
            destination=dest,
            departure_city=plan.departure_city,
            days=plan.days,
            nights=plan.nights,
            transport_preference=plan.transport_preference,
            accommodation_preference=plan.accommodation_preference,
        )
        plan.update_evaluation(
            cost_breakdown=breakdown._asdict(),
            feasibility_status=feasibility["status"],
            itinerary=itinerary,
        )
        return {
            "plan": plan,
            "destination": dest,
            "breakdown": breakdown,
            "feasibility": feasibility,
        }

    def create_trip_plan(
        self,
        available_budget: float,
        travellers: int,
        destination_name: str,
        departure_city: str,
        days: int,
        nights: int,
        travel_category: str = "Standard",
        transport_preference: str = "Bus",
        accommodation_preference: str = "Standard Hotel",
        destination_type: str = "Any",
    ) -> dict:
        """Create and evaluate a draft TripPlan without confirming or persisting yet."""
        dest = self.get_destination(destination_name)
        plan = TripPlan(
            available_budget=available_budget,
            travellers=travellers,
            destination_name=dest.name,
            departure_city=departure_city,
            days=days,
            nights=nights,
            travel_category=travel_category,
            transport_preference=transport_preference,
            accommodation_preference=accommodation_preference,
            destination_type=destination_type,
            confirmed=False,
        )
        evaluation = self._evaluate_plan(plan)
        self._draft_plan = plan
        self._activity_log.append(
            f"Created draft trip to {dest.name} ({plan.days}D/{plan.nights}N, {plan.travellers} pax)."
        )
        return evaluation

    def get_optimization_report(self, plan: TripPlan | None = None) -> dict:
        """Compute dynamic alternatives for the given or current draft/active plan."""
        target = plan or self._draft_plan or self._active_plan
        if target is None:
            raise ValueError("No trip plan available to optimize.")
        dest = self.get_destination(target.destination_name)
        params = {
            "available_budget": target.available_budget,
            "travellers": target.travellers,
            "days": target.days,
            "nights": target.nights,
            "travel_category": target.travel_category,
            "transport_preference": target.transport_preference,
            "accommodation_preference": target.accommodation_preference,
            "destination_type": target.destination_type,
        }
        calc_params = {k: v for k, v in params.items() if k != "destination_type"}
        breakdown = self._calculator.calculate(destination=dest, **calc_params)
        return self._optimizer.optimize(self._destinations, dest, params, breakdown)

    def modify_draft(self, **updates) -> dict:
        """Modify one or more parameters on a working draft without altering confirmed plan."""
        source = self._draft_plan or self._active_plan
        if source is None:
            raise ValueError("No active or draft trip plan exists to modify.")

        dest_name = updates.get("destination_name", source.destination_name)
        dest = self.get_destination(dest_name)

        updated_plan = TripPlan(
            available_budget=updates.get("available_budget", source.available_budget),
            travellers=updates.get("travellers", source.travellers),
            destination_name=dest.name,
            departure_city=updates.get("departure_city", source.departure_city),
            days=updates.get("days", source.days),
            nights=updates.get("nights", source.nights),
            travel_category=updates.get("travel_category", source.travel_category),
            transport_preference=updates.get("transport_preference", source.transport_preference),
            accommodation_preference=updates.get(
                "accommodation_preference", source.accommodation_preference
            ),
            destination_type=updates.get("destination_type", source.destination_type),
            record_id=source.record_id,
            created_at=source.created_at,
            confirmed=False,
        )
        evaluation = self._evaluate_plan(updated_plan)
        self._draft_plan = updated_plan
        self._activity_log.append(f"Modified draft trip {updated_plan.trip_id} ({dest.name}).")
        return evaluation

    def apply_alternative(self, alternative: OptimizationAlternative) -> dict:
        """Apply a selected OptimizationAlternative to the working draft."""
        return self.modify_draft(
            destination_name=alternative.destination_name,
            travellers=alternative.travellers,
            days=alternative.days,
            nights=alternative.nights,
            travel_category=alternative.travel_category,
            transport_preference=alternative.transport_preference,
            accommodation_preference=alternative.accommodation_preference,
        )

    def confirm_draft(self) -> TripPlan:
        """Confirm the current draft plan, promote it to active, and persist to JSON."""
        target = self._draft_plan or self._active_plan
        if target is None:
            raise ValueError("No trip plan exists to confirm.")
        confirmed = target.clone()
        confirmed.confirm()

        replaced = False
        for idx, existing in enumerate(self._confirmed_trips):
            if existing.trip_id == confirmed.trip_id:
                self._confirmed_trips[idx] = confirmed
                replaced = True
                break
        if not replaced:
            self._confirmed_trips.append(confirmed)

        self._active_plan = confirmed
        self._draft_plan = None
        self._data_manager.save_trips_raw([trip.to_dict() for trip in self._confirmed_trips])
        self._activity_log.append(f"Confirmed and saved trip {confirmed.trip_id} ({confirmed.destination_name}).")
        return confirmed

    def cancel_draft(self) -> TripPlan | None:
        """Discard uncommitted draft changes and preserve the previous confirmed plan."""
        if self._draft_plan is not None:
            self._activity_log.append(
                f"Cancelled draft modifications for {self._draft_plan.trip_id}."
            )
        self._draft_plan = None
        return self._active_plan

    def select_saved_trip(self, trip_id: str) -> TripPlan:
        """Load a previously confirmed trip into active_plan for viewing or editing."""
        for trip in self._confirmed_trips:
            if trip.trip_id == trip_id:
                self._active_plan = trip
                self._draft_plan = None
                return trip
        raise KeyError(f"Saved trip '{trip_id}' not found.")
