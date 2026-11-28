"""Smart Life Planner – Menu-driven CLI & Live Web UI launcher."""

import argparse
from pathlib import Path
from typing import Callable

from pdf.pdf_generator import PDFGenerationError, PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.report_generator import ReportGenerator
from services.trip_planner import TripPlanner
from utils.calculations import format_pkr
from utils.data_manager import DataCorruptedError, DataManager
from utils.validators import (
    MAX_TRAVELLERS,
    MAX_TRIP_DAYS,
    VALID_ACCOMMODATION_OPTIONS,
    VALID_BUDGET_TYPES,
    VALID_DESTINATION_TYPES,
    VALID_TRANSPORT_OPTIONS,
    VALID_TRAVEL_CATEGORIES,
    validate_budget_month,
    validate_choice,
    validate_date_string,
    validate_non_empty_text,
    validate_non_negative_amount,
    validate_positive_amount,
    validate_positive_int,
    validate_trip_duration,
)


class SmartLifePlanner:
    """Top-level interactive controller integrating Trip Planner, Budget Manager, and Reports."""

    def __init__(
        self,
        base_dir: str | Path | None = None,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self._input = input_fn
        self._output = output_fn
        self._data_manager = DataManager(base_dir=base_dir)
        self._data_manager.ensure_directories()

        self._trip_planner = TripPlanner(data_manager=self._data_manager)
        self._budget_manager = MonthlyBudgetManager(data_manager=self._data_manager)
        self._report_generator = ReportGenerator(data_manager=self._data_manager)
        self._pdf_generator = PDFReportGenerator(
            data_manager=self._data_manager,
            report_generator=self._report_generator,
        )

    @property
    def trip_planner(self) -> TripPlanner:
        return self._trip_planner

    @property
    def budget_manager(self) -> MonthlyBudgetManager:
        return self._budget_manager

    @property
    def report_generator(self) -> ReportGenerator:
        return self._report_generator

    @property
    def pdf_generator(self) -> PDFReportGenerator:
        return self._pdf_generator

    def _say(self, text: str = "") -> None:
        self._output(text)

    def _ask(self, prompt: str) -> str:
        return self._input(prompt).strip()

    def _prompt_validated(self, prompt: str, validator: Callable[[str], object]):
        """Prompt until a valid value is entered or user enters 'cancel'."""
        while True:
            raw = self._ask(prompt)
            try:
                return validator(raw)
            except ValueError as exc:
                self._say(f"  [!] {exc}")

    def _prompt_choice(self, label: str, options: tuple[str, ...] | list[str]) -> str:
        """Display numbered options and accept either number or exact text."""
        self._say(f"\nSelect {label}:")
        for idx, opt in enumerate(options, start=1):
            self._say(f"  {idx}. {opt}")
        while True:
            raw = self._ask(f"Enter choice (1-{len(options)} or name): ")
            if raw.isdigit():
                idx = int(raw)
                if 1 <= idx <= len(options):
                    return options[idx - 1]
            try:
                return validate_choice(raw, options, field_name=label)
            except ValueError as exc:
                self._say(f"  [!] {exc}")

    def _display_startup_warnings(self) -> None:
        warnings = self._trip_planner.load_warnings + self._budget_manager.load_warnings
        for warning in warnings:
            self._say(f"  [Warning] {warning}")

    # ------------------------------------------------------------------
    # Main Menu
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Start the interactive Smart Life Planner main menu loop."""
        self._say("=" * 68)
        self._say("        SMART LIFE PLANNER — Pakistan Trip & Monthly Budget")
        self._say("=" * 68)
        self._display_startup_warnings()

        while True:
            self._say("\n--- Main Menu ---")
            self._say("1. Pakistan Trip Planner")
            self._say("2. Monthly Budget Manager")
            self._say("3. View Previous Reports")
            self._say("4. Developer Information")
            self._say("5. Exit")

            choice = self._ask("Choose an option (1-5): ")
            if choice == "1":
                self.trip_planner_menu()
            elif choice == "2":
                self.budget_manager_menu()
            elif choice == "3":
                self.view_previous_reports()
            elif choice == "4":
                self.show_developer_info()
            elif choice == "5":
                self._say("\nThank you for using Smart Life Planner. Goodbye!")
                break
            else:
                self._say("  [!] Invalid menu option. Please enter a number between 1 and 5.")

    # ------------------------------------------------------------------
    # Module 1: Pakistan Trip Planner
    # ------------------------------------------------------------------
    def trip_planner_menu(self) -> None:
        """Interactive submenu for Pakistan Trip Planner."""
        while True:
            current = self._trip_planner.draft_plan or self._trip_planner.active_plan
            status_tag = (
                f"{current.destination_name} ({'Draft' if self._trip_planner.draft_plan else 'Confirmed'})"
                if current
                else "None"
            )
            self._say(f"\n--- Pakistan Trip Planner [Active: {status_tag}] ---")
            self._say("1. Plan a New Pakistan Trip")
            self._say("2. Modify / Review Current Trip Plan")
            self._say("3. View Day-Wise Itinerary")
            self._say("4. Browse Destinations & Cost Estimates")
            self._say("5. Load Previously Confirmed Trip")
            self._say("6. Generate Confirmed Trip PDF Report")
            self._say("7. Back to Main Menu")

            choice = self._ask("Choose an option (1-7): ")
            if choice == "1":
                self._flow_create_trip()
            elif choice == "2":
                self._flow_modify_trip()
            elif choice == "3":
                self._flow_view_itinerary()
            elif choice == "4":
                self._flow_browse_destinations()
            elif choice == "5":
                self._flow_load_saved_trip()
            elif choice == "6":
                self._flow_generate_trip_pdf()
            elif choice == "7":
                if self._trip_planner.draft_plan is not None:
                    ans = self._ask(
                        "You have unconfirmed draft trip changes. Confirm before leaving? (y/n): "
                    ).lower()
                    if ans == "y":
                        confirmed = self._trip_planner.confirm_draft()
                        self._say(f"  [OK] Trip {confirmed.trip_id} confirmed and saved.")
                    else:
                        self._trip_planner.cancel_draft()
                        self._say("  [Info] Draft discarded; previous confirmed plan preserved.")
                break
            else:
                self._say("  [!] Invalid option. Please enter a number between 1 and 7.")

    def _flow_browse_destinations(self) -> None:
        dest_type = self._prompt_choice("Destination Type Filter", VALID_DESTINATION_TYPES)
        destinations = self._trip_planner.filter_destinations(dest_type)
        if not destinations:
            self._say("  No destinations found for the selected category.")
            return
        self._say(f"\nNote: {self._trip_planner.disclaimer}")
        self._say("-" * 82)
        self._say(
            f"{'Destination':<14}{'Region':<30}{'Category':<18}{'Transport':<12}{'Room/Night':<12}"
        )
        self._say("-" * 82)
        for dest in destinations:
            self._say(
                f"{dest.name:<14}{dest.region:<30}{dest.category:<18}"
                f"{dest.transport_cost_per_person:<12,.0f}{dest.accommodation_cost_per_room_night:<12,.0f}"
            )
        self._say("-" * 82)

    def _display_trip_evaluation(self, evaluation: dict) -> None:
        plan = evaluation["plan"]
        cb = evaluation["breakdown"]
        feas = evaluation["feasibility"]

        self._say("\n" + "=" * 68)
        self._say(
            f"Trip Summary: {plan.destination_name} | {plan.days} Day(s) / {plan.nights} Night(s) | "
            f"{plan.travellers} Traveller(s)"
        )
        self._say(
            f"Departure: {plan.departure_city} | Category: {plan.travel_category} | "
            f"Transport: {plan.transport_preference} | Stay: "
            f"{'None (Day Trip)' if plan.nights == 0 else plan.accommodation_preference}"
        )
        self._say("-" * 68)
        self._say(f"  Transportation ({format_pkr(cb.transportation_cost_per_person)} x {plan.travellers}): {format_pkr(cb.transportation_cost)}")
        self._say(f"  Accommodation ({cb.required_rooms} room(s) x {plan.nights} night(s)): {format_pkr(cb.accommodation_cost)}")
        self._say(f"  Food ({format_pkr(cb.food_cost_per_person_day)} x {plan.travellers} x {plan.days} day(s)): {format_pkr(cb.food_cost)}")
        self._say(f"  Activities & Sightseeing:  {format_pkr(cb.activities_cost)}")
        self._say(f"  Miscellaneous:             {format_pkr(cb.misc_cost)}")
        self._say(f"  Emergency Allowance (10%): {format_pkr(cb.emergency_allowance)}")
        self._say("-" * 68)
        self._say(f"  Total Estimated Cost:      {format_pkr(cb.total_cost)} (Per Person: {format_pkr(cb.cost_per_person)})")
        self._say(f"  Available Budget:          {format_pkr(cb.available_budget)}")
        self._say(f"  Feasibility Status:        {feas['status']}")
        self._say(f"  {feas['message']}")
        for note in feas["explanation_notes"]:
            self._say(f"  * {note}")
        self._say(f"  Disclaimer: {self._trip_planner.disclaimer}")
        self._say("=" * 68)

    def _offer_optimization(self, evaluation: dict) -> dict:
        if evaluation["feasibility"]["is_feasible"]:
            return evaluation

        opt = self._trip_planner.get_optimization_report(evaluation["plan"])
        inc = opt["budget_increase"]
        self._say("\n--- Intelligent Optimization & Feasible Alternatives ---")
        self._say(
            f"1. Increase Budget: Minimum required {format_pkr(inc['minimum_required_budget'])} "
            f"(+ {format_pkr(inc['additional_budget_needed'])} needed)."
        )
        ranked = opt["ranked_alternatives"]
        if not ranked:
            self._say(f"  [!] {opt['summary_message']}")
            return evaluation

        self._say("2. Ranked Feasible Alternatives (strictly within your available budget):")
        for idx, alt in enumerate(ranked[:8], start=1):
            self._say(
                f"   [{idx}] {alt.strategy}: {alt.description} | "
                f"Pax: {alt.travellers}, {alt.days}D/{alt.nights}N | "
                f"{alt.travel_category}/{alt.transport_preference}/{alt.accommodation_preference} | "
                f"Cost: {format_pkr(alt.total_cost)} | Remaining: {format_pkr(alt.remaining_budget)} "
                f"(Score: {alt.score})"
            )

        pick = self._ask(
            "Enter alternative number to apply to draft (or press Enter to keep current draft): "
        )
        if pick.isdigit():
            idx = int(pick)
            if 1 <= idx <= min(8, len(ranked)):
                new_eval = self._trip_planner.apply_alternative(ranked[idx - 1])
                self._display_trip_evaluation(new_eval)
                return new_eval
        return evaluation

    def _flow_create_trip(self) -> None:
        self._say("\n--- Plan a New Pakistan Trip ---")
        budget = self._prompt_validated(
            "Available budget (PKR): ", lambda v: validate_positive_amount(v, "Available budget")
        )
        travellers = self._prompt_validated(
            f"Number of travellers (1-{MAX_TRAVELLERS}): ",
            lambda v: validate_positive_int(v, "Travellers", 1, MAX_TRAVELLERS),
        )
        dest_type = self._prompt_choice("Preferred Destination Type", VALID_DESTINATION_TYPES)
        filtered = self._trip_planner.filter_destinations(dest_type)
        dest_names = [d.name for d in filtered]
        dest_name = self._prompt_choice("Destination", dest_names)
        dest = self._trip_planner.get_destination(dest_name)

        departure_city = self._prompt_validated(
            "Departure city: ", lambda v: validate_non_empty_text(v, "Departure city")
        )
        while True:
            days = self._prompt_validated(
                f"Number of days (1-{MAX_TRIP_DAYS}): ",
                lambda v: validate_positive_int(v, "Trip days", 1, MAX_TRIP_DAYS),
            )
            nights = self._prompt_validated(
                "Number of nights (0 for day trip, <= days): ",
                lambda v: validate_positive_int(v, "Trip nights", 0, MAX_TRIP_DAYS),
            )
            try:
                validate_trip_duration(days, nights)
                break
            except ValueError as exc:
                self._say(f"  [!] {exc}")

        travel_category = self._prompt_choice("Travel Category", dest.supported_travel_categories)
        transport = self._prompt_choice("Transportation", dest.supported_transport_options)
        accommodation = (
            "Standard Hotel"
            if nights == 0
            else self._prompt_choice("Accommodation", dest.supported_accommodation_options)
        )

        evaluation = self._trip_planner.create_trip_plan(
            available_budget=budget,
            travellers=travellers,
            destination_name=dest.name,
            departure_city=departure_city,
            days=days,
            nights=nights,
            travel_category=travel_category,
            transport_preference=transport,
            accommodation_preference=accommodation,
            destination_type=dest_type,
        )
        self._display_trip_evaluation(evaluation)
        if not evaluation["feasibility"]["is_feasible"]:
            self._offer_optimization(evaluation)

        confirm = self._ask("Confirm and save this trip plan now? (y/n): ").lower()
        if confirm == "y":
            confirmed = self._trip_planner.confirm_draft()
            self._say(f"  [OK] Trip plan {confirmed.trip_id} confirmed and saved.")
        else:
            self._say("  [Info] Plan kept as unconfirmed draft. You can modify, confirm, or cancel from the Trip Planner menu.")

    def _flow_modify_trip(self) -> None:
        source = self._trip_planner.draft_plan or self._trip_planner.active_plan
        if source is None:
            self._say("  [!] No active or draft trip plan. Create or load a trip first.")
            return

        while True:
            current = self._trip_planner.draft_plan or self._trip_planner.active_plan
            self._say(
                f"\n--- Modify Trip ({current.destination_name}, Budget {format_pkr(current.available_budget)}, "
                f"{current.travellers} pax, {current.days}D/{current.nights}N) ---"
            )
            self._say("1. Change Available Budget")
            self._say("2. Change Number of Travellers")
            self._say("3. Change Destination")
            self._say("4. Change Days and/or Nights")
            self._say("5. Change Travel Category / Transport / Accommodation")
            self._say("6. View Current Evaluation & Optimization Options")
            self._say("7. Confirm & Save Changes")
            self._say("8. Cancel Changes (Revert to Last Confirmed Plan)")

            choice = self._ask("Choose an option (1-8): ")
            try:
                if choice == "1":
                    new_budget = self._prompt_validated(
                        "New budget (PKR): ", lambda v: validate_positive_amount(v, "Budget")
                    )
                    ev = self._trip_planner.modify_draft(available_budget=new_budget)
                    self._display_trip_evaluation(ev)
                elif choice == "2":
                    new_pax = self._prompt_validated(
                        f"New travellers (1-{MAX_TRAVELLERS}): ",
                        lambda v: validate_positive_int(v, "Travellers", 1, MAX_TRAVELLERS),
                    )
                    ev = self._trip_planner.modify_draft(travellers=new_pax)
                    self._display_trip_evaluation(ev)
                elif choice == "3":
                    dest_name = self._prompt_choice(
                        "Destination", [d.name for d in self._trip_planner.destinations]
                    )
                    dest = self._trip_planner.get_destination(dest_name)
                    trans = (
                        current.transport_preference
                        if current.transport_preference in dest.supported_transport_options
                        else dest.supported_transport_options[0]
                    )
                    accom = (
                        current.accommodation_preference
                        if current.accommodation_preference in dest.supported_accommodation_options
                        else dest.supported_accommodation_options[0]
                    )
                    ev = self._trip_planner.modify_draft(
                        destination_name=dest.name,
                        transport_preference=trans,
                        accommodation_preference=accom,
                    )
                    self._display_trip_evaluation(ev)
                elif choice == "4":
                    new_days = self._prompt_validated(
                        f"New days (1-{MAX_TRIP_DAYS}): ",
                        lambda v: validate_positive_int(v, "Trip days", 1, MAX_TRIP_DAYS),
                    )
                    new_nights = self._prompt_validated(
                        "New nights (0 <= nights <= days): ",
                        lambda v: validate_positive_int(v, "Trip nights", 0, MAX_TRIP_DAYS),
                    )
                    ev = self._trip_planner.modify_draft(days=new_days, nights=new_nights)
                    self._display_trip_evaluation(ev)
                elif choice == "5":
                    dest = self._trip_planner.get_destination(current.destination_name)
                    cat = self._prompt_choice("Travel Category", dest.supported_travel_categories)
                    trans = self._prompt_choice("Transportation", dest.supported_transport_options)
                    accom = (
                        current.accommodation_preference
                        if current.nights == 0
                        else self._prompt_choice(
                            "Accommodation", dest.supported_accommodation_options
                        )
                    )
                    ev = self._trip_planner.modify_draft(
                        travel_category=cat,
                        transport_preference=trans,
                        accommodation_preference=accom,
                    )
                    self._display_trip_evaluation(ev)
                elif choice == "6":
                    ev = self._trip_planner.modify_draft()
                    self._display_trip_evaluation(ev)
                    if not ev["feasibility"]["is_feasible"]:
                        self._offer_optimization(ev)
                elif choice == "7":
                    confirmed = self._trip_planner.confirm_draft()
                    self._say(f"  [OK] Trip {confirmed.trip_id} confirmed and saved.")
                    break
                elif choice == "8":
                    self._trip_planner.cancel_draft()
                    self._say("  [Info] Unconfirmed modifications cancelled.")
                    break
                else:
                    self._say("  [!] Invalid option.")
            except ValueError as exc:
                self._say(f"  [!] Could not apply modification: {exc}")

    def _flow_view_itinerary(self) -> None:
        plan = self._trip_planner.draft_plan or self._trip_planner.active_plan
        if plan is None:
            self._say("  [!] No active or draft trip plan.")
            return
        self._say(f"\n--- Day-Wise Itinerary for {plan.destination_name} ({plan.days}D/{plan.nights}N) ---")
        for day_item in plan.itinerary:
            self._say(f"\nDay {day_item['day']}: {day_item['title']}")
            for act in day_item["activities"]:
                self._say(f"  - {act}")
            self._say(f"  Stay: {day_item['stay']}")

    def _flow_load_saved_trip(self) -> None:
        trips = self._trip_planner.confirmed_trips
        if not trips:
            self._say("  No previously confirmed trips found.")
            return
        self._say("\nSaved Confirmed Trips:")
        for idx, trip in enumerate(trips, start=1):
            self._say(
                f"  {idx}. [{trip.trip_id}] {trip.destination_name} | "
                f"{trip.days}D/{trip.nights}N | {trip.travellers} pax | "
                f"Budget: {format_pkr(trip.available_budget)} ({trip.feasibility_status})"
            )
        pick = self._ask(f"Select trip number (1-{len(trips)}): ")
        if pick.isdigit() and 1 <= int(pick) <= len(trips):
            loaded = self._trip_planner.select_saved_trip(trips[int(pick) - 1].trip_id)
            self._say(f"  [OK] Loaded confirmed trip {loaded.trip_id} ({loaded.destination_name}).")
        else:
            self._say("  [!] Invalid selection.")

    def _flow_generate_trip_pdf(self) -> None:
        if self._trip_planner.draft_plan is not None and self._trip_planner.active_plan is None:
            self._say("  [!] Please confirm your trip plan before generating a PDF report.")
            return
        if self._trip_planner.draft_plan is not None:
            self._say("  [!] You have unconfirmed draft changes. Confirm or cancel them first.")
            return
        plan = self._trip_planner.active_plan
        if plan is None:
            self._say("  [!] No confirmed trip plan selected.")
            return
        try:
            pdf_path = self._pdf_generator.generate_trip_pdf(
                plan=plan,
                disclaimer=self._trip_planner.disclaimer,
            )
            self._say(f"  [OK] Trip PDF report generated: {pdf_path}")
        except (ValueError, FileNotFoundError, DataCorruptedError, PDFGenerationError) as exc:
            self._say(f"  [!] Unable to generate Trip PDF: {exc}")

    # ------------------------------------------------------------------
    # Module 2: Monthly Budget Manager
    # ------------------------------------------------------------------
    def budget_manager_menu(self) -> None:
        """Interactive submenu for Monthly Budget Manager."""
        while True:
            active = self._budget_manager.active_budget
            tag = (
                f"{active.month} ({active.budget_type}, {'Confirmed' if active.is_confirmed else 'Draft'})"
                if active
                else "None"
            )
            self._say(f"\n--- Monthly Budget Manager [Active: {tag}] ---")
            self._say("1. Create a New Monthly Budget")
            self._say("2. Load Existing Monthly Budget")
            self._say("3. Manage Categories & Planned Amounts")
            self._say("4. Record Actual Expense")
            self._say("5. Update or Delete Expense")
            self._say("6. View All Expenses & Category Breakdown")
            self._say("7. View Financial Summary & Overspending")
            self._say("8. Confirm Budget & Generate PDF Report")
            self._say("9. Back to Main Menu")

            choice = self._ask("Choose an option (1-9): ")
            if choice == "1":
                self._flow_create_budget()
            elif choice == "2":
                self._flow_load_budget()
            elif choice == "3":
                self._flow_manage_categories()
            elif choice == "4":
                self._flow_record_expense()
            elif choice == "5":
                self._flow_update_delete_expense()
            elif choice == "6":
                self._flow_view_expenses()
            elif choice == "7":
                self._flow_view_budget_summary()
            elif choice == "8":
                self._flow_confirm_and_budget_pdf()
            elif choice == "9":
                break
            else:
                self._say("  [!] Invalid option. Please enter a number between 1 and 9.")

    def _flow_create_budget(self) -> None:
        self._say("\n--- Create Monthly Budget ---")
        month = self._prompt_validated(
            "Budget month (YYYY-MM or 'Month YYYY', e.g., 2026-11): ", validate_budget_month
        )
        budget_type = self._prompt_choice("Budget Type", VALID_BUDGET_TYPES)
        total_available = self._prompt_validated(
            "Total monthly available amount (PKR): ",
            lambda v: validate_positive_amount(v, "Monthly available amount"),
        )
        budget = self._budget_manager.create_budget(
            month=month,
            budget_type=budget_type,
            total_available=total_available,
        )
        self._say(f"  [OK] Created {budget.budget_type} budget {budget.budget_id} for {budget.month}.")

        set_now = self._ask("Set planned amounts for categories now? (y/n): ").lower()
        if set_now == "y":
            for cat in budget.categories:
                raw = self._ask(f"  Planned amount for '{cat}' (Enter to keep 0): ")
                if raw == "":
                    continue
                try:
                    amt = validate_non_negative_amount(raw, f"Planned amount for {cat}")
                    self._budget_manager.set_planned_amount(cat, amt)
                except ValueError as exc:
                    self._say(f"  [!] {exc} (kept 0.00)")

    def _flow_load_budget(self) -> None:
        budgets = self._budget_manager.budgets
        if not budgets:
            self._say("  No saved monthly budgets found.")
            return
        self._say("\nSaved Monthly Budgets:")
        for idx, b in enumerate(budgets, start=1):
            self._say(
                f"  {idx}. [{b.budget_id}] {b.month} | {b.budget_type} | "
                f"Available: {format_pkr(b.total_available)} | Expenses: {len(b.expenses)}"
            )
        pick = self._ask(f"Select budget number (1-{len(budgets)}): ")
        if pick.isdigit() and 1 <= int(pick) <= len(budgets):
            loaded = self._budget_manager.select_budget(budgets[int(pick) - 1].budget_id)
            self._say(f"  [OK] Selected budget {loaded.budget_id} ({loaded.month}).")
        else:
            self._say("  [!] Invalid selection.")

    def _flow_manage_categories(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        while True:
            self._say("\n--- Categories & Planned Allocations ---")
            for cat, planned in budget.categories.items():
                self._say(f"  - {cat:<28} Planned: {format_pkr(planned)}")
            self._say("\n1. Add Custom Category")
            self._say("2. Set / Update Planned Amount")
            self._say("3. Rename Category")
            self._say("4. Remove Category")
            self._say("5. Back")
            sub = self._ask("Choose (1-5): ")
            try:
                if sub == "1":
                    name = self._prompt_validated(
                        "Custom category name: ", lambda v: validate_non_empty_text(v, "Category")
                    )
                    amt = self._prompt_validated(
                        "Planned amount (PKR, >= 0): ",
                        lambda v: validate_non_negative_amount(v, "Planned amount"),
                    )
                    added = self._budget_manager.add_category(name, amt)
                    self._say(f"  [OK] Added category '{added}'.")
                elif sub == "2":
                    cat = self._prompt_choice("Category", list(budget.categories.keys()))
                    amt = self._prompt_validated(
                        f"New planned amount for '{cat}' (PKR): ",
                        lambda v: validate_non_negative_amount(v, "Planned amount"),
                    )
                    self._budget_manager.set_planned_amount(cat, amt)
                    self._say(f"  [OK] Updated '{cat}' planned amount to {format_pkr(amt)}.")
                elif sub == "3":
                    cat = self._prompt_choice("Category to Rename", list(budget.categories.keys()))
                    new_name = self._prompt_validated(
                        "New category name: ", lambda v: validate_non_empty_text(v, "Category name")
                    )
                    self._budget_manager.update_category(cat, new_name=new_name)
                    self._say(f"  [OK] Renamed '{cat}' to '{new_name}'.")
                elif sub == "4":
                    cat = self._prompt_choice("Category to Remove", list(budget.categories.keys()))
                    self._budget_manager.remove_category(cat)
                    self._say(f"  [OK] Removed category '{cat}'.")
                elif sub == "5":
                    break
                else:
                    self._say("  [!] Invalid option.")
            except (ValueError, KeyError) as exc:
                self._say(f"  [!] {exc}")

    def _flow_record_expense(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        cat = self._prompt_choice("Expense Category", list(budget.categories.keys()))
        amount = self._prompt_validated(
            "Expense amount (PKR): ", lambda v: validate_positive_amount(v, "Expense amount")
        )
        description = self._prompt_validated(
            "Description: ", lambda v: validate_non_empty_text(v, "Description")
        )
        date = self._prompt_validated("Date (YYYY-MM-DD): ", validate_date_string)
        try:
            exp = self._budget_manager.record_expense(
                category=cat, amount=amount, description=description, date=date
            )
            self._say(f"  [OK] Recorded expense {exp.expense_id}: {format_pkr(exp.amount)} in {exp.category}.")
        except (ValueError, KeyError) as exc:
            self._say(f"  [!] {exc}")

    def _flow_update_delete_expense(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        if not budget.expenses:
            self._say("  No expenses recorded yet.")
            return
        self._flow_view_expenses()
        exp_id = self._ask("Enter Expense ID to modify or delete: ")
        action = self._ask("Choose action — (u)pdate or (d)elete: ").lower()
        try:
            if action == "d":
                removed = self._budget_manager.delete_expense(exp_id)
                self._say(f"  [OK] Deleted expense {removed.expense_id}.")
            elif action == "u":
                raw_amt = self._ask("New amount (Enter to keep unchanged): ")
                new_amt = (
                    validate_positive_amount(raw_amt, "Expense amount") if raw_amt else None
                )
                raw_desc = self._ask("New description (Enter to keep unchanged): ")
                new_desc = raw_desc if raw_desc else None
                raw_date = self._ask("New date YYYY-MM-DD (Enter to keep unchanged): ")
                new_date = validate_date_string(raw_date) if raw_date else None
                updated = self._budget_manager.update_expense(
                    exp_id, amount=new_amt, description=new_desc, date=new_date
                )
                self._say(f"  [OK] Updated expense {updated.expense_id}.")
            else:
                self._say("  [!] Invalid action.")
        except (ValueError, KeyError) as exc:
            self._say(f"  [!] {exc}")

    def _flow_view_expenses(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        expenses = self._budget_manager.get_all_expenses()
        if not expenses:
            self._say("  No expenses recorded in this budget.")
            return
        self._say("\n--- Recorded Expenses ---")
        for exp in expenses:
            self._say(
                f"  [{exp.expense_id}] {exp.date} | {exp.category:<24} | "
                f"{format_pkr(exp.amount):<14} | {exp.description}"
            )
        grouped = self._budget_manager.get_expenses_by_category()
        self._say("\n--- Category Totals ---")
        for cat, items in grouped.items():
            total = sum(e.amount for e in items)
            self._say(f"  {cat:<28} ({len(items)} item(s)): {format_pkr(total)}")

    def _flow_view_budget_summary(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        summary = self._budget_manager.calculate_summary(budget)
        self._say("\n" + "=" * 72)
        self._say(f"Monthly Financial Summary — {summary.month} ({summary.budget_type})")
        self._say("-" * 72)
        self._say(f"  Total Available Budget:   {format_pkr(summary.total_available)}")
        self._say(f"  Total Planned Expenses:   {format_pkr(summary.total_planned)}")
        self._say(f"  Total Actual Expenses:    {format_pkr(summary.total_actual)}")
        self._say(f"  Remaining Balance:        {format_pkr(summary.remaining_balance)}")
        self._say(f"  Unallocated Amount:       {format_pkr(summary.unallocated_amount)}")
        self._say(f"  Savings:                  {format_pkr(summary.savings)} ({summary.savings_percentage:.2f}%)")
        if summary.is_over_allocated:
            self._say("  [!] Warning: Planned expenses exceed total available budget!")
        if summary.is_overall_overspent:
            self._say("  [!] Alert: Overall actual spending exceeds total available budget!")
        self._say("-" * 72)
        self._say(f"{'Category':<28}{'Planned':>14}{'Actual':>14}{'Diff':>14}  Status")
        for row in summary.category_breakdowns:
            flag = "OVERSPENT" if row.is_overspent else "OK"
            self._say(
                f"{row.category:<28}{format_pkr(row.planned):>14}"
                f"{format_pkr(row.actual):>14}{format_pkr(row.difference):>14}  {flag}"
            )
        self._say("=" * 72)

    def _flow_confirm_and_budget_pdf(self) -> None:
        budget = self._budget_manager.active_budget
        if budget is None:
            self._say("  [!] Create or load a monthly budget first.")
            return
        self._flow_view_budget_summary()
        ans = self._ask("Confirm this monthly budget and generate PDF report? (y/n): ").lower()
        if ans != "y":
            self._say("  [Info] Budget not confirmed; PDF generation cancelled.")
            return
        confirmed = self._budget_manager.confirm_budget(budget)
        summary = self._budget_manager.calculate_summary(confirmed)
        try:
            pdf_path = self._pdf_generator.generate_budget_pdf(confirmed, summary)
            self._say(f"  [OK] Monthly Financial PDF generated: {pdf_path}")
        except (ValueError, FileNotFoundError, DataCorruptedError, PDFGenerationError) as exc:
            self._say(f"  [!] Unable to generate Monthly Budget PDF: {exc}")

    # ------------------------------------------------------------------
    # Reports & Developer Info
    # ------------------------------------------------------------------
    def view_previous_reports(self) -> None:
        """Display references to previously generated PDF reports."""
        reports = self._report_generator.list_previous_reports()
        self._say("\n--- Previously Generated Reports ---")
        if not reports:
            self._say("  No PDF reports have been generated yet.")
            return
        for idx, rep in enumerate(reports, start=1):
            path_obj = Path(rep.get("file_path", ""))
            exists_label = "Available" if path_obj.exists() else "Missing on disk"
            self._say(
                f"  {idx}. [{rep.get('report_id')}] {rep.get('report_type')} — "
                f"{rep.get('title')} | {rep.get('generated_at')} | {exists_label}"
            )
            self._say(f"     Path: {rep.get('file_path')}")

    def show_developer_info(self) -> None:
        """Display developer metadata loaded from config/developer.json."""
        self._say("\n--- Developer Information ---")
        try:
            dev = self._report_generator.get_developer_info()
            self._say(f"  Name:   {dev['developer_name']}")
            self._say(f"  GitHub: {dev['github_username']}")
            self._say(f"  Email:  {dev['email']}")
        except (FileNotFoundError, DataCorruptedError, ValueError) as exc:
            self._say(f"  [!] Developer configuration error: {exc}")


def main() -> None:
    """Entry point for Smart Life Planner (CLI by default, or --web for live UI)."""
    parser = argparse.ArgumentParser(description="Smart Life Planner")
    parser.add_argument("--web", action="store_true", help="Launch live local web application")
    parser.add_argument("--host", default="127.0.0.1", help="Web server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Web server port (default: 8000)")
    args = parser.parse_args()

    if args.web:
        from web_app import run_web_server

        run_web_server(host=args.host, port=args.port)
        return

    app = SmartLifePlanner()
    try:
        app.run()
    except (KeyboardInterrupt, EOFError):
        print("\nSession ended by user.")


if __name__ == "__main__":
    main()
