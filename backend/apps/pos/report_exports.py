from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any

import arabic_reshaper  # type: ignore[import-untyped]
from bidi.algorithm import get_display  # type: ignore[import-untyped]
from django.utils import timezone
from openpyxl import Workbook  # type: ignore[import-untyped]
from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore[import-untyped]
from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
from reportlab.lib import colors  # type: ignore[import-untyped]
from reportlab.lib.enums import TA_LEFT, TA_RIGHT  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import A4, landscape  # type: ignore[import-untyped]
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore[import-untyped]
from reportlab.lib.units import mm  # type: ignore[import-untyped]
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.organizations.models import Organization
from apps.pos.models import POSSale, POSShift

MAX_XLSX_SALES = 10_000
MAX_PDF_SALES = 1_000

_HEADER_FILL = PatternFill("solid", fgColor="173A5E")
_HEADER_FONT = Font(color="FFFFFF", bold=True)
_MONEY_FORMAT = '#,##0.00 "SYP"'
_DATETIME_FORMAT = "yyyy-mm-dd hh:mm"

_LABELS = {
    "en": {
        "title": "POS sales report",
        "organization": "Organization",
        "period": "Period",
        "generated_at": "Generated at",
        "timezone": "Timezone",
        "summary": "Summary",
        "registers": "Registers",
        "sales": "Sales",
        "shifts": "Shifts",
        "metric": "Metric",
        "value": "Value",
        "register_count": "Registers",
        "active_register_count": "Active registers",
        "open_shift_count": "Open shifts",
        "closed_shift_count": "Closed shifts in period",
        "sale_count": "Sales count",
        "gross_sales_syp": "Gross sales",
        "discounts_syp": "Discounts",
        "refunds_syp": "Refunds",
        "net_sales_syp": "Net sales",
        "average_sale_syp": "Average sale",
        "cash_difference_syp": "Cash difference",
        "code": "Register code",
        "name": "Register name",
        "cashier": "Cashier",
        "status": "Status",
        "opened_at": "Opened at",
        "closed_at": "Closed at",
        "expected_cash": "Expected cash",
        "actual_cash": "Actual cash",
        "difference": "Difference",
        "sale_number": "Sale number",
        "completed_at": "Completed at",
        "subtotal": "Subtotal",
        "discount": "Discount",
        "total": "Total",
        "refunded": "Refunded",
        "net": "Net",
        "page": "Page",
        "no_sales": "No sales in the selected period.",
        "no_shifts": "No shifts in the selected period.",
    },
    "ar": {
        "title": "تقرير مبيعات الكاشير",
        "organization": "المتجر",
        "period": "الفترة",
        "generated_at": "وقت إنشاء التقرير",
        "timezone": "المنطقة الزمنية",
        "summary": "الملخص",
        "registers": "نقاط الكاشير",
        "sales": "المبيعات",
        "shifts": "الورديات",
        "metric": "البيان",
        "value": "القيمة",
        "register_count": "عدد نقاط الكاشير",
        "active_register_count": "نقاط الكاشير الفعالة",
        "open_shift_count": "الورديات المفتوحة",
        "closed_shift_count": "الورديات المغلقة ضمن الفترة",
        "sale_count": "عدد عمليات البيع",
        "gross_sales_syp": "إجمالي المبيعات",
        "discounts_syp": "الخصومات",
        "refunds_syp": "المرتجعات",
        "net_sales_syp": "صافي المبيعات",
        "average_sale_syp": "متوسط الفاتورة",
        "cash_difference_syp": "فرق الصندوق",
        "code": "رمز نقطة الكاشير",
        "name": "اسم نقطة الكاشير",
        "cashier": "موظف الكاشير",
        "status": "الحالة",
        "opened_at": "وقت الفتح",
        "closed_at": "وقت الإغلاق",
        "expected_cash": "النقد المتوقع",
        "actual_cash": "النقد الفعلي",
        "difference": "الفرق",
        "sale_number": "رقم الفاتورة",
        "completed_at": "وقت البيع",
        "subtotal": "المجموع الفرعي",
        "discount": "الخصم",
        "total": "الإجمالي",
        "refunded": "المسترجع",
        "net": "الصافي",
        "page": "الصفحة",
        "no_sales": "لا توجد مبيعات ضمن الفترة المحددة.",
        "no_shifts": "لا توجد ورديات ضمن الفترة المحددة.",
    },
}

_STATUS_LABELS = {
    "en": {
        "open": "Open",
        "closed": "Closed",
        "completed": "Completed",
        "partially_refunded": "Partially refunded",
        "refunded": "Refunded",
    },
    "ar": {
        "open": "مفتوحة",
        "closed": "مغلقة",
        "completed": "مكتملة",
        "partially_refunded": "مرتجعة جزئيًا",
        "refunded": "مرتجعة بالكامل",
    },
}


def export_row_limit(file_format: str) -> int:
    return MAX_PDF_SALES if file_format == "pdf" else MAX_XLSX_SALES


def _labels(language: str) -> dict[str, str]:
    return _LABELS["ar" if language == "ar" else "en"]


def _cashier_name(record: Any) -> str:
    name = record.cashier.user.full_name.strip()
    return f"{record.cashier.employee_code} — {name}" if name else record.cashier.employee_code


def _local_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return timezone.localtime(value).replace(tzinfo=None)


def _status(value: str, language: str) -> str:
    return _STATUS_LABELS["ar" if language == "ar" else "en"].get(value, value)


def _style_sheet(sheet: Any, widths: tuple[int, ...], *, rtl: bool) -> None:
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    sheet.sheet_view.rightToLeft = rtl
    for cell in sheet[1]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(
                horizontal="right" if rtl else "left",
                vertical="top",
            )


def build_pos_report_workbook(
    *,
    organization: Organization,
    report: dict[str, Any],
    sales: Iterable[POSSale],
    shifts: Iterable[POSShift],
    language: str,
) -> bytes:
    labels = _labels(language)
    rtl = language == "ar"
    workbook = Workbook()
    summary = workbook.active
    summary.title = labels["summary"]
    summary.sheet_view.rightToLeft = rtl
    summary.column_dimensions["A"].width = 32
    summary.column_dimensions["B"].width = 28
    summary.append([labels["title"], organization.display_name(language)])
    summary.append(
        [
            labels["period"],
            f"{report['period']['date_from']} — {report['period']['date_to']}",
        ]
    )
    summary.append([labels["generated_at"], _local_naive(report["generated_at"])])
    summary.append([labels["timezone"], report["period"]["timezone"]])
    summary.append([])
    summary.append([labels["metric"], labels["value"]])
    for cell in summary[6]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    money_keys = {
        "gross_sales_syp",
        "discounts_syp",
        "refunds_syp",
        "net_sales_syp",
        "average_sale_syp",
        "cash_difference_syp",
    }
    for key, value in report["totals"].items():
        summary.append([labels[key], value])
        if key in money_keys:
            summary.cell(summary.max_row, 2).number_format = _MONEY_FORMAT
    summary["B3"].number_format = _DATETIME_FORMAT
    for row in summary.iter_rows():
        for cell in row:
            cell.alignment = Alignment(horizontal="right" if rtl else "left", vertical="top")

    register_sheet = workbook.create_sheet(labels["registers"])
    register_sheet.append(
        [
            labels["code"],
            labels["name"],
            labels["sale_count"],
            labels["gross_sales_syp"],
            labels["refunds_syp"],
            labels["net_sales_syp"],
        ]
    )
    for row in report["by_register"]:
        register_sheet.append(
            [
                row["code"],
                row["name_ar"] if language == "ar" else row["name_en"],
                row["sale_count"],
                row["gross_sales_syp"],
                row["refunds_syp"],
                row["net_sales_syp"],
            ]
        )
    _style_sheet(register_sheet, (18, 30, 18, 22, 22, 22), rtl=rtl)
    for row in register_sheet.iter_rows(min_row=2, min_col=4, max_col=6):
        for cell in row:
            cell.number_format = _MONEY_FORMAT

    sales_sheet = workbook.create_sheet(labels["sales"])
    sales_sheet.append(
        [
            labels["sale_number"],
            labels["completed_at"],
            labels["code"],
            labels["cashier"],
            labels["status"],
            labels["subtotal"],
            labels["discount"],
            labels["total"],
            labels["refunded"],
            labels["net"],
        ]
    )
    for sale in sales:
        sales_sheet.append(
            [
                sale.sale_number,
                _local_naive(sale.completed_at),
                sale.register.code,
                _cashier_name(sale),
                _status(sale.status, language),
                sale.subtotal_syp,
                sale.discount_syp,
                sale.total_syp,
                sale.refunded_syp,
                sale.total_syp - sale.refunded_syp,
            ]
        )
    _style_sheet(sales_sheet, (22, 22, 18, 30, 22, 20, 20, 20, 20, 20), rtl=rtl)
    for row in sales_sheet.iter_rows(min_row=2):
        row[1].number_format = _DATETIME_FORMAT
        for cell in row[5:10]:
            cell.number_format = _MONEY_FORMAT

    shifts_sheet = workbook.create_sheet(labels["shifts"])
    shifts_sheet.append(
        [
            labels["code"],
            labels["cashier"],
            labels["status"],
            labels["opened_at"],
            labels["closed_at"],
            labels["expected_cash"],
            labels["actual_cash"],
            labels["difference"],
        ]
    )
    for shift in shifts:
        shifts_sheet.append(
            [
                shift.register.code,
                _cashier_name(shift),
                _status(shift.status, language),
                _local_naive(shift.opened_at),
                _local_naive(shift.closed_at),
                shift.expected_cash_syp,
                shift.actual_cash_syp,
                shift.difference_syp,
            ]
        )
    _style_sheet(shifts_sheet, (18, 30, 18, 22, 22, 22, 22, 22), rtl=rtl)
    for row in shifts_sheet.iter_rows(min_row=2):
        row[3].number_format = _DATETIME_FORMAT
        row[4].number_format = _DATETIME_FORMAT
        for cell in row[5:8]:
            cell.number_format = _MONEY_FORMAT

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _font_paths() -> tuple[Path, Path]:
    candidates = (
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    )
    for regular, bold in candidates:
        if regular.exists() and bold.exists():
            return regular, bold
    raise RuntimeError("A Unicode TrueType font is required to generate POS PDF reports.")


def _register_pdf_fonts() -> None:
    if "RoyalMarketSans" in pdfmetrics.getRegisteredFontNames():
        return
    regular, bold = _font_paths()
    pdfmetrics.registerFont(TTFont("RoyalMarketSans", str(regular)))
    pdfmetrics.registerFont(TTFont("RoyalMarketSans-Bold", str(bold)))


def _pdf_text(value: Any) -> str:
    text = "" if value is None else str(value)
    if any("\u0600" <= character <= "\u06ff" for character in text):
        text = get_display(arabic_reshaper.reshape(text))
    return escape(text)


def _money(value: Any) -> str:
    return f"{Decimal(value):,.2f} SYP"


def _pdf_cell(value: Any, style: Any) -> Any:
    return Paragraph(_pdf_text(value), style)


def build_pos_report_pdf(
    *,
    organization: Organization,
    report: dict[str, Any],
    sales: Iterable[POSSale],
    shifts: Iterable[POSShift],
    language: str,
) -> bytes:
    _register_pdf_fonts()
    labels = _labels(language)
    rtl = language == "ar"
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=labels["title"],
        author=organization.display_name(language),
    )
    sample_styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "RoyalMarketBody",
        parent=sample_styles["BodyText"],
        fontName="RoyalMarketSans",
        fontSize=8,
        leading=11,
        alignment=TA_RIGHT if rtl else TA_LEFT,
    )
    heading = ParagraphStyle(
        "RoyalMarketHeading",
        parent=body,
        fontName="RoyalMarketSans-Bold",
        fontSize=15,
        leading=20,
        spaceAfter=8,
    )
    section = ParagraphStyle(
        "RoyalMarketSection",
        parent=body,
        fontName="RoyalMarketSans-Bold",
        fontSize=11,
        leading=15,
        spaceBefore=8,
        spaceAfter=5,
    )
    header_style = ParagraphStyle(
        "RoyalMarketTableHeader",
        parent=body,
        fontName="RoyalMarketSans-Bold",
        textColor=colors.white,
        alignment=TA_RIGHT if rtl else TA_LEFT,
    )
    table_style = TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173A5E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9D3DE")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
    )

    story: list[Any] = [
        _pdf_cell(labels["title"], heading),
        _pdf_cell(
            f"{labels['organization']}: {organization.display_name(language)}",
            body,
        ),
        _pdf_cell(
            f"{labels['period']}: {report['period']['date_from']} — {report['period']['date_to']}",
            body,
        ),
        _pdf_cell(
            f"{labels['generated_at']}: "
            f"{timezone.localtime(report['generated_at']).strftime('%Y-%m-%d %H:%M')}",
            body,
        ),
        Spacer(1, 4 * mm),
        _pdf_cell(labels["summary"], section),
    ]

    money_keys = {
        "gross_sales_syp",
        "discounts_syp",
        "refunds_syp",
        "net_sales_syp",
        "average_sale_syp",
        "cash_difference_syp",
    }
    summary_data = [
        [_pdf_cell(labels["metric"], header_style), _pdf_cell(labels["value"], header_style)]
    ]
    for key, value in report["totals"].items():
        summary_data.append(
            [
                _pdf_cell(labels[key], body),
                _pdf_cell(_money(value) if key in money_keys else value, body),
            ]
        )
    summary_table = Table(summary_data, colWidths=(95 * mm, 55 * mm), repeatRows=1)
    summary_table.setStyle(table_style)
    story.extend([summary_table, Spacer(1, 4 * mm), _pdf_cell(labels["registers"], section)])

    register_headers = (
        "code",
        "name",
        "sale_count",
        "gross_sales_syp",
        "refunds_syp",
        "net_sales_syp",
    )
    register_data = [[_pdf_cell(labels[key], header_style) for key in register_headers]]
    for row in report["by_register"]:
        register_data.append(
            [
                _pdf_cell(row["code"], body),
                _pdf_cell(row["name_ar"] if rtl else row["name_en"], body),
                _pdf_cell(row["sale_count"], body),
                _pdf_cell(_money(row["gross_sales_syp"]), body),
                _pdf_cell(_money(row["refunds_syp"]), body),
                _pdf_cell(_money(row["net_sales_syp"]), body),
            ]
        )
    register_table = Table(
        register_data,
        colWidths=(28 * mm, 47 * mm, 25 * mm, 40 * mm, 40 * mm, 40 * mm),
        repeatRows=1,
    )
    register_table.setStyle(table_style)
    story.extend([register_table, PageBreak(), _pdf_cell(labels["sales"], section)])

    sale_headers = (
        "sale_number",
        "completed_at",
        "code",
        "cashier",
        "status",
        "total",
        "refunded",
        "net",
    )
    sale_data = [[_pdf_cell(labels[key], header_style) for key in sale_headers]]
    sale_count = 0
    for sale in sales:
        sale_count += 1
        sale_data.append(
            [
                _pdf_cell(sale.sale_number, body),
                _pdf_cell(timezone.localtime(sale.completed_at).strftime("%Y-%m-%d %H:%M"), body),
                _pdf_cell(sale.register.code, body),
                _pdf_cell(_cashier_name(sale), body),
                _pdf_cell(_status(sale.status, language), body),
                _pdf_cell(_money(sale.total_syp), body),
                _pdf_cell(_money(sale.refunded_syp), body),
                _pdf_cell(_money(sale.total_syp - sale.refunded_syp), body),
            ]
        )
    if sale_count:
        sales_table = Table(
            sale_data,
            colWidths=(29 * mm, 35 * mm, 23 * mm, 42 * mm, 34 * mm, 32 * mm, 32 * mm, 32 * mm),
            repeatRows=1,
        )
        sales_table.setStyle(table_style)
        story.append(sales_table)
    else:
        story.append(_pdf_cell(labels["no_sales"], body))

    story.extend([PageBreak(), _pdf_cell(labels["shifts"], section)])
    shift_headers = (
        "code",
        "cashier",
        "status",
        "opened_at",
        "closed_at",
        "expected_cash",
        "actual_cash",
        "difference",
    )
    shift_data = [[_pdf_cell(labels[key], header_style) for key in shift_headers]]
    shift_count = 0
    for shift in shifts:
        shift_count += 1
        shift_data.append(
            [
                _pdf_cell(shift.register.code, body),
                _pdf_cell(_cashier_name(shift), body),
                _pdf_cell(_status(shift.status, language), body),
                _pdf_cell(timezone.localtime(shift.opened_at).strftime("%Y-%m-%d %H:%M"), body),
                _pdf_cell(
                    timezone.localtime(shift.closed_at).strftime("%Y-%m-%d %H:%M")
                    if shift.closed_at
                    else "—",
                    body,
                ),
                _pdf_cell(_money(shift.expected_cash_syp), body),
                _pdf_cell(
                    _money(shift.actual_cash_syp) if shift.actual_cash_syp is not None else "—",
                    body,
                ),
                _pdf_cell(
                    _money(shift.difference_syp) if shift.difference_syp is not None else "—", body
                ),
            ]
        )
    if shift_count:
        shifts_table = Table(
            shift_data,
            colWidths=(23 * mm, 40 * mm, 25 * mm, 35 * mm, 35 * mm, 34 * mm, 34 * mm, 34 * mm),
            repeatRows=1,
        )
        shifts_table.setStyle(table_style)
        story.append(shifts_table)
    else:
        story.append(_pdf_cell(labels["no_shifts"], body))

    def add_page_number(canvas: Any, document_template: Any) -> None:
        del document_template
        canvas.saveState()
        canvas.setFont("RoyalMarketSans", 8)
        canvas.setFillColor(colors.HexColor("#5F6F7F"))
        canvas.drawRightString(
            landscape(A4)[0] - 12 * mm,
            7 * mm,
            _pdf_text(f"{labels['page']} {canvas.getPageNumber()}"),
        )
        canvas.restoreState()

    document.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    return output.getvalue()
