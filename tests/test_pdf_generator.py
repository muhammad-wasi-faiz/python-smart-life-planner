"""Tests for ReportGenerator and ReportLab PDFReportGenerator."""

import base64
import json
from pathlib import Path
import re
import zlib

import pytest

from pdf.pdf_generator import PDFReportGenerator
from services.budget_manager import MonthlyBudgetManager
from services.report_generator import ReportGenerator
from services.trip_planner import TripPlanner
from utils.calculations import format_pkr
from utils.data_manager import DataManager


def _extract_pdf_page_streams(pdf_path: Path) -> list[str]:
    """Decode ReportLab ASCII85 + FlateDecode page content streams using Python stdlib."""
    raw_bytes = pdf_path.read_bytes()
    streams = re.findall(rb"stream\r?\n(.*?)endstream", raw_bytes, flags=re.DOTALL)
    decoded_pages: list[str] = []
    for chunk in streams:
        stripped = chunk.strip()
        text = ""
        if stripped.endswith(b"~>"):
            try:
                flate_bytes = base64.a85decode(stripped[:-2], adobe=False)
                text = zlib.decompress(flate_bytes).decode("latin-1", errors="ignore")
            except Exception:
                text = ""
        if not text:
            try:
                text = zlib.decompress(stripped).decode("latin-1", errors="ignore")
            except zlib.error:
                text = stripped.decode("latin-1", errors="ignore")
        if "Page " in text or "Smart Life Planner" in text:
            decoded_pages.append(text)
    return decoded_pages


def test_pdf_refused_before_confirmation(isolated_env: DataManager):
    planner = TripPlanner(data_manager=isolated_env)
    ev = planner.create_trip_plan(
        available_budget=80000,
        travellers=2,
        destination_name="Murree",
        departure_city="Islamabad",
        days=2,
        nights=1,
    )
    pdf_gen = PDFReportGenerator(data_manager=isolated_env)
    with pytest.raises(ValueError, match="confirmed"):
        pdf_gen.generate_trip_pdf(ev["plan"])

    manager = MonthlyBudgetManager(data_manager=isolated_env)
    budget = manager.create_budget("2026-11", "Home & Kitchen", 50000)
    summary = manager.calculate_summary(budget)
    with pytest.raises(ValueError, match="confirmed"):
        pdf_gen.generate_budget_pdf(budget, summary)


def test_confirmed_trip_multipage_pdf_calculations_and_footer_every_page(isolated_env: DataManager):
    planner = TripPlanner(data_manager=isolated_env)
    # 12 days produces enough itinerary rows to span multiple A4 pages
    planner.create_trip_plan(
        available_budget=500000,
        travellers=3,
        destination_name="Hunza",
        departure_city="Islamabad",
        days=12,
        nights=11,
        travel_category="Standard",
        transport_preference="Bus",
        accommodation_preference="Standard Hotel",
    )
    confirmed_trip = planner.confirm_draft()
    pdf_gen = PDFReportGenerator(data_manager=isolated_env)

    # Remove reports directory to verify automatic recreation
    for item in isolated_env.reports_dir.iterdir():
        item.unlink()
    isolated_env.reports_dir.rmdir()
    assert not isolated_env.reports_dir.exists()

    pdf_path = pdf_gen.generate_trip_pdf(confirmed_trip, disclaimer=planner.disclaimer)
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 1000

    page_streams = _extract_pdf_page_streams(pdf_path)
    assert len(page_streams) >= 2, "Expected multi-page PDF for 12-day itinerary."

    dev = isolated_env.load_developer_config()
    total_pages = len(page_streams)
    for idx, page_text in enumerate(page_streams, start=1):
        assert dev["github_username"] in page_text
        assert dev["email"] in page_text
        assert f"Page {idx} of {total_pages}" in page_text

    combined_text = "\n".join(page_streams)
    assert format_pkr(confirmed_trip.cost_breakdown["total_cost"]) in combined_text
    assert format_pkr(confirmed_trip.available_budget) in combined_text
    assert "Hunza" in combined_text


def test_confirmed_budget_pdf_and_duplicate_filename_protection(isolated_env: DataManager):
    manager = MonthlyBudgetManager(data_manager=isolated_env)
    budget = manager.create_budget("2026-11", "Home & Kitchen", 90000)
    manager.set_planned_amount("Grocery", 20000)
    manager.set_planned_amount("Rent", 35000)
    manager.record_expense("Grocery", 24000, "Monthly groceries", "2026-11-04")
    manager.record_expense("Rent", 35000, "House rent", "2026-11-01")

    confirmed = manager.confirm_budget(budget)
    summary = manager.calculate_summary(confirmed)

    report_gen = ReportGenerator(data_manager=isolated_env)
    report_data = report_gen.build_budget_report_data(confirmed, summary)
    assert report_data["savings"] == 31000.0
    assert "Monthly Financial Report" in report_gen.format_budget_summary_text(report_data)

    pdf_gen = PDFReportGenerator(data_manager=isolated_env, report_generator=report_gen)
    first_pdf = pdf_gen.generate_budget_pdf(confirmed, summary, filename="nov_budget")
    second_pdf = pdf_gen.generate_budget_pdf(confirmed, summary, filename="nov_budget")

    assert first_pdf.exists()
    assert second_pdf.exists()
    assert first_pdf != second_pdf
    assert second_pdf.name == "nov_budget_1.pdf"

    page_streams = _extract_pdf_page_streams(first_pdf)
    combined = "\n".join(page_streams)
    assert format_pkr(summary.total_actual) in combined
    assert format_pkr(summary.savings) in combined
    assert "muhammadwasifaiz" in combined


def test_pdf_rejects_invalid_report_data_and_missing_developer_email(isolated_env: DataManager):
    pdf_gen = PDFReportGenerator(data_manager=isolated_env)
    with pytest.raises(ValueError):
        pdf_gen.generate_trip_pdf("not-a-trip")  # type: ignore[arg-type]

    planner = TripPlanner(data_manager=isolated_env)
    planner.create_trip_plan(100000, 2, "Murree", "Lahore", 2, 1)
    confirmed = planner.confirm_draft()

    isolated_env.developer_config_file.write_text(
        json.dumps({"developer_name": "Dev", "github_username": "dev", "email": ""}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        pdf_gen.generate_trip_pdf(confirmed)
