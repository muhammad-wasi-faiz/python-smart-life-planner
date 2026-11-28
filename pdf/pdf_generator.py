"""Professional ReportLab PDF generator for confirmed trips and monthly budgets."""

from datetime import datetime
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from models.budget import Budget
from models.trip import TripPlan
from services.budget_manager import BudgetSummary
from services.report_generator import BaseReportGenerator, ReportGenerator
from utils.calculations import format_pkr
from utils.data_manager import DataManager


class PDFGenerationError(RuntimeError):
    """Raised when PDF generation fails due to I/O or rendering errors."""


class _FooterCanvas(canvas.Canvas):
    """Two-pass ReportLab canvas drawing developer footer and page X of Y on every page."""

    def __init__(self, *args, developer_info: dict, header_title: str, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._developer_info = developer_info
        self._header_title = header_title

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_width, page_height = A4
        margin = 18 * mm
        page_num = self._pageNumber

        self.saveState()
        if page_num > 1:
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(margin, page_height - 14 * mm, page_width - margin, page_height - 14 * mm)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#475569"))
            self.drawString(margin, page_height - 12 * mm, self._header_title)

        footer_y = 11 * mm
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(margin, footer_y + 5 * mm, page_width - margin, footer_y + 5 * mm)

        dev_text = (
            f"Developer: {self._developer_info['developer_name']} | "
            f"GitHub: {self._developer_info['github_username']} | "
            f"Email: {self._developer_info['email']}"
        )
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#334155"))
        self.drawString(margin, footer_y, dev_text)
        self.drawRightString(page_width - margin, footer_y, f"Page {page_num} of {total_pages}")
        self.restoreState()


class PDFReportGenerator(BaseReportGenerator):
    """Generates multi-page formatted PDF reports using ReportLab."""

    _PRIMARY = colors.HexColor("#0F4C5C")
    _ACCENT = colors.HexColor("#1D7874")
    _LIGHT_BG = colors.HexColor("#F1F5F9")
    _BORDER = colors.HexColor("#CBD5E1")
    _ALERT_BG = colors.HexColor("#FEE2E2")
    _OK_BG = colors.HexColor("#DCFCE7")

    def __init__(
        self,
        data_manager: DataManager | None = None,
        report_generator: ReportGenerator | None = None,
    ) -> None:
        super().__init__(data_manager=data_manager)
        self._report_generator = report_generator or ReportGenerator(self.data_manager)
        self._styles = self._build_styles()

    @staticmethod
    def _build_styles() -> dict[str, ParagraphStyle]:
        base = getSampleStyleSheet()
        return {
            "brand": ParagraphStyle(
                "SLPBrand",
                parent=base["Heading1"],
                fontSize=18,
                leading=22,
                textColor=colors.HexColor("#0F4C5C"),
                spaceAfter=2,
            ),
            "title": ParagraphStyle(
                "SLPTitle",
                parent=base["Heading2"],
                fontSize=13,
                leading=17,
                textColor=colors.HexColor("#1E293B"),
                spaceAfter=8,
            ),
            "section": ParagraphStyle(
                "SLPSection",
                parent=base["Heading3"],
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#0F4C5C"),
                spaceBefore=10,
                spaceAfter=5,
            ),
            "body": ParagraphStyle(
                "SLPBody",
                parent=base["Normal"],
                fontSize=9.5,
                leading=13,
                textColor=colors.HexColor("#1E293B"),
            ),
            "note": ParagraphStyle(
                "SLPNote",
                parent=base["Normal"],
                fontSize=8.5,
                leading=12,
                textColor=colors.HexColor("#475569"),
            ),
        }

    def _get_unique_pdf_path(
        self,
        prefix: str,
        label: str,
        output_dir: str | Path | None = None,
        filename: str | None = None,
    ) -> Path:
        """Resolve a guaranteed-unique PDF path inside the reports directory."""
        reports_dir = Path(output_dir) if output_dir else self.data_manager.reports_dir
        reports_dir.mkdir(parents=True, exist_ok=True)

        if filename:
            stem = Path(filename).stem
        else:
            safe_label = re.sub(r"[^A-Za-z0-9_-]+", "_", label).strip("_") or "report"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            stem = f"{prefix}_{safe_label}_{stamp}"

        candidate = reports_dir / f"{stem}.pdf"
        counter = 1
        while candidate.exists():
            candidate = reports_dir / f"{stem}_{counter}.pdf"
            counter += 1
        return candidate

    def _styled_table(
        self,
        rows: list[list],
        col_widths: list[float],
        header_row: bool = True,
        right_align_cols: tuple[int, ...] = (),
        extra_styles: list | None = None,
    ) -> Table:
        table = Table(rows, colWidths=col_widths, repeatRows=1 if header_row else 0)
        styles = [
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, self._BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        if header_row:
            styles.extend(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self._PRIMARY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, self._LIGHT_BG]),
                ]
            )
        else:
            styles.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, self._LIGHT_BG]))

        for col_idx in right_align_cols:
            styles.append(("ALIGN", (col_idx, 0), (col_idx, -1), "RIGHT"))

        if extra_styles:
            styles.extend(extra_styles)
        table.setStyle(TableStyle(styles))
        return table

    def _render_pdf(
        self,
        filepath: Path,
        story: list,
        developer_info: dict,
        header_title: str,
    ) -> Path:
        try:
            doc = SimpleDocTemplate(
                str(filepath),
                pagesize=A4,
                leftMargin=18 * mm,
                rightMargin=18 * mm,
                topMargin=18 * mm,
                bottomMargin=22 * mm,
            )
            doc.build(
                story,
                canvasmaker=lambda *args, **kwargs: _FooterCanvas(
                    *args,
                    developer_info=developer_info,
                    header_title=header_title,
                    **kwargs,
                ),
            )
        except Exception as exc:
            if filepath.exists():
                try:
                    filepath.unlink()
                except OSError:
                    pass
            raise PDFGenerationError(f"Failed to generate PDF report '{filepath}': {exc}") from exc
        return filepath

    def generate_trip_pdf(
        self,
        plan: TripPlan,
        disclaimer: str = "",
        output_dir: str | Path | None = None,
        filename: str | None = None,
        record_reference: bool = True,
    ) -> Path:
        """Generate a formatted multi-page PDF report for a confirmed TripPlan."""
        report = self._report_generator.build_trip_report_data(
            plan=plan,
            disclaimer=disclaimer,
            require_confirmed=True,
        )
        developer = report["developer"]
        cb = report["cost_breakdown"]
        pdf_path = self._get_unique_pdf_path(
            prefix="trip_plan",
            label=report["destination"],
            output_dir=output_dir,
            filename=filename,
        )

        story = [
            Paragraph("Smart Life Planner", self._styles["brand"]),
            Paragraph("Pakistan Trip Plan", self._styles["title"]),
            HRFlowable(width="100%", thickness=1, color=self._ACCENT, spaceAfter=8),
        ]

        meta_rows = [
            ["Report ID", report["report_id"], "Generated Date", report["generated_at"]],
            ["Trip ID", report["trip_id"], "Feasibility Status", report["feasibility_status"]],
        ]
        story.append(
            self._styled_table(
                meta_rows,
                col_widths=[28 * mm, 59 * mm, 32 * mm, 55 * mm],
                header_row=False,
                extra_styles=[
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ],
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Trip Overview & Preferences", self._styles["section"]))
        overview_rows = [
            ["Parameter", "Details", "Parameter", "Details"],
            ["Destination", report["destination"], "Destination Type", report["destination_type"]],
            ["Departure City", report["departure_city"], "Travellers", str(report["travellers"])],
            [
                "Duration",
                f"{report['days']} Day(s) / {report['nights']} Night(s)",
                "Travel Category",
                report["travel_category"],
            ],
            [
                "Transportation",
                report["transport_preference"],
                "Accommodation",
                "None (Zero-Night Trip)"
                if report["nights"] == 0
                else report["accommodation_preference"],
            ],
        ]
        story.append(
            self._styled_table(
                overview_rows,
                col_widths=[34 * mm, 53 * mm, 34 * mm, 53 * mm],
                header_row=True,
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Estimated Financial Breakdown (PKR)", self._styles["section"]))
        balance_label = "Budget Shortage" if cb["shortage"] > 0 else "Remaining Budget"
        balance_value = cb["shortage"] if cb["shortage"] > 0 else cb["remaining_budget"]
        cost_rows = [
            ["Expense Component", "Calculation Basis", "Amount (PKR)"],
            [
                "Transportation",
                f"{format_pkr(cb.get('transportation_cost_per_person', 0))} x {report['travellers']} traveller(s)",
                format_pkr(cb["transportation_cost"]),
            ],
            [
                "Accommodation",
                f"{cb.get('required_rooms', 0)} room(s) x {report['nights']} night(s)",
                format_pkr(cb["accommodation_cost"]),
            ],
            [
                "Food & Meals",
                f"{format_pkr(cb.get('food_cost_per_person_day', 0))} x {report['travellers']} x {report['days']} day(s)",
                format_pkr(cb["food_cost"]),
            ],
            ["Activities & Sightseeing", "Destination excursions & entry fees", format_pkr(cb["activities_cost"])],
            ["Miscellaneous", "Local transfers & incidental expenses", format_pkr(cb["misc_cost"])],
            [
                "Emergency Allowance",
                f"{int(cb.get('emergency_allowance_rate', 0.10) * 100)}% contingency buffer",
                format_pkr(cb["emergency_allowance"]),
            ],
            ["Total Estimated Cost", "Complete trip estimate", format_pkr(cb["total_cost"])],
            ["Cost Per Person", f"Total / {report['travellers']} traveller(s)", format_pkr(cb["cost_per_person"])],
            ["Available Budget", "User declared budget", format_pkr(report["available_budget"])],
            [balance_label, report["feasibility_status"], format_pkr(balance_value)],
        ]
        status_bg = self._ALERT_BG if cb["shortage"] > 0 else self._OK_BG
        story.append(
            self._styled_table(
                cost_rows,
                col_widths=[48 * mm, 82 * mm, 44 * mm],
                header_row=True,
                right_align_cols=(2,),
                extra_styles=[
                    ("FONTNAME", (0, 7), (-1, 7), "Helvetica-Bold"),
                    ("FONTNAME", (0, 10), (-1, 10), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 10), (-1, 10), status_bg),
                ],
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Day-Wise Itinerary", self._styles["section"]))
        itinerary_rows = [["Day", "Plan & Activities", "Accommodation / Stay"]]
        for day_item in report["itinerary"]:
            activities_html = "<br/>".join(f"• {act}" for act in day_item.get("activities", []))
            plan_cell = Paragraph(
                f"<b>{day_item.get('title', '')}</b><br/>{activities_html}",
                self._styles["body"],
            )
            stay_cell = Paragraph(day_item.get("stay", ""), self._styles["body"])
            itinerary_rows.append([f"Day {day_item.get('day')}", plan_cell, stay_cell])

        story.append(
            self._styled_table(
                itinerary_rows,
                col_widths=[18 * mm, 112 * mm, 44 * mm],
                header_row=True,
                extra_styles=[("VALIGN", (0, 1), (-1, -1), "TOP")],
            )
        )
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Note: {report['disclaimer']}", self._styles["note"]))

        self._render_pdf(
            filepath=pdf_path,
            story=story,
            developer_info=developer,
            header_title=f"Smart Life Planner | Pakistan Trip Plan ({report['report_id']})",
        )

        if record_reference:
            self.data_manager.append_report_reference(
                {
                    "report_id": report["report_id"],
                    "report_type": "Pakistan Trip Plan",
                    "title": f"{report['destination']} ({report['days']}D/{report['nights']}N)",
                    "generated_at": report["generated_at"],
                    "file_path": str(pdf_path),
                    "total_amount": cb["total_cost"],
                    "status": report["feasibility_status"],
                }
            )
        return pdf_path

    def generate_budget_pdf(
        self,
        budget: Budget,
        summary: BudgetSummary,
        output_dir: str | Path | None = None,
        filename: str | None = None,
        record_reference: bool = True,
    ) -> Path:
        """Generate a formatted multi-page PDF report for a confirmed Monthly Budget."""
        report = self._report_generator.build_budget_report_data(
            budget=budget,
            summary=summary,
            require_confirmed=True,
        )
        developer = report["developer"]
        pdf_path = self._get_unique_pdf_path(
            prefix="monthly_budget",
            label=report["month"],
            output_dir=output_dir,
            filename=filename,
        )

        story = [
            Paragraph("Smart Life Planner", self._styles["brand"]),
            Paragraph("Monthly Financial Report", self._styles["title"]),
            HRFlowable(width="100%", thickness=1, color=self._ACCENT, spaceAfter=8),
        ]

        meta_rows = [
            ["Report ID", report["report_id"], "Report Date", report["generated_at"]],
            ["Budget Month", report["month"], "Budget Type", report["budget_type"]],
            ["Budget ID", report["budget_id"], "Total Available", format_pkr(report["total_available"])],
        ]
        story.append(
            self._styled_table(
                meta_rows,
                col_widths=[28 * mm, 59 * mm, 32 * mm, 55 * mm],
                header_row=False,
                extra_styles=[
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ],
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Financial Summary", self._styles["section"]))
        overall_status = "OVERSPENT" if report["is_overall_overspent"] else "WITHIN BUDGET"
        summary_rows = [
            ["Metric", "Value"],
            ["Total Available Budget", format_pkr(report["total_available"])],
            ["Total Planned Expenses", format_pkr(report["total_planned"])],
            ["Total Actual Expenses", format_pkr(report["total_actual"])],
            ["Remaining Balance", format_pkr(report["remaining_balance"])],
            ["Unallocated Amount", format_pkr(report["unallocated_amount"])],
            ["Savings", format_pkr(report["savings"])],
            ["Savings Percentage", f"{report['savings_percentage']:.2f}%"],
            ["Overall Budget Status", overall_status],
        ]
        status_bg = self._ALERT_BG if report["is_overall_overspent"] else self._OK_BG
        story.append(
            self._styled_table(
                summary_rows,
                col_widths=[100 * mm, 74 * mm],
                header_row=True,
                right_align_cols=(1,),
                extra_styles=[
                    ("FONTNAME", (0, 8), (-1, 8), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 8), (-1, 8), status_bg),
                ],
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Category-Wise Breakdown", self._styles["section"]))
        cat_rows = [["Category", "Planned (PKR)", "Actual (PKR)", "Difference (PKR)", "Status"]]
        extra_cat_styles: list = []
        for row_idx, item in enumerate(report["category_breakdowns"], start=1):
            status_label = "OVERSPENT" if item["is_overspent"] else "On Track"
            cat_rows.append(
                [
                    Paragraph(item["category"], self._styles["body"]),
                    format_pkr(item["planned"]),
                    format_pkr(item["actual"]),
                    format_pkr(item["difference"]),
                    status_label,
                ]
            )
            if item["is_overspent"]:
                extra_cat_styles.append(("BACKGROUND", (0, row_idx), (-1, row_idx), self._ALERT_BG))
                extra_cat_styles.append(("FONTNAME", (4, row_idx), (4, row_idx), "Helvetica-Bold"))

        story.append(
            self._styled_table(
                cat_rows,
                col_widths=[56 * mm, 32 * mm, 32 * mm, 32 * mm, 22 * mm],
                header_row=True,
                right_align_cols=(1, 2, 3),
                extra_styles=extra_cat_styles,
            )
        )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Overspending & Allocation Alerts", self._styles["section"]))
        if report["overspending_categories"]:
            overspent_lines = ", ".join(
                f"{item['category']} (+{format_pkr(item['overspent_amount'])})"
                for item in report["overspending_categories"]
            )
            story.append(
                Paragraph(f"<b>Overspending Categories:</b> {overspent_lines}", self._styles["body"])
            )
        else:
            story.append(Paragraph("<b>Overspending Categories:</b> None.", self._styles["body"]))

        if report["is_over_allocated"]:
            story.append(
                Paragraph(
                    f"<b>Allocation Warning:</b> Planned categories exceed total available budget by "
                    f"{format_pkr(abs(report['unallocated_amount']))}.",
                    self._styles["body"],
                )
            )
        story.append(Spacer(1, 8))

        story.append(Paragraph("Recorded Expense Transactions", self._styles["section"]))
        if report["expenses"]:
            exp_rows = [["ID", "Date", "Category", "Description", "Amount (PKR)"]]
            for exp in report["expenses"]:
                exp_rows.append(
                    [
                        exp["expense_id"],
                        exp["date"],
                        Paragraph(exp["category"], self._styles["body"]),
                        Paragraph(exp["description"], self._styles["body"]),
                        format_pkr(exp["amount"]),
                    ]
                )
            story.append(
                self._styled_table(
                    exp_rows,
                    col_widths=[25 * mm, 24 * mm, 38 * mm, 55 * mm, 32 * mm],
                    header_row=True,
                    right_align_cols=(4,),
                )
            )
        else:
            story.append(Paragraph("No expenses were recorded for this month.", self._styles["note"]))

        self._render_pdf(
            filepath=pdf_path,
            story=story,
            developer_info=developer,
            header_title=f"Smart Life Planner | Monthly Financial Report ({report['report_id']})",
        )

        if record_reference:
            self.data_manager.append_report_reference(
                {
                    "report_id": report["report_id"],
                    "report_type": "Monthly Financial Report",
                    "title": f"{report['month']} - {report['budget_type']}",
                    "generated_at": report["generated_at"],
                    "file_path": str(pdf_path),
                    "total_amount": report["total_actual"],
                    "status": overall_status,
                }
            )
        return pdf_path
