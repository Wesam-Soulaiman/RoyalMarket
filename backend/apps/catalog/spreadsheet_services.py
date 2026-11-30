from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any
from uuid import UUID
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]
from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore[import-untyped]
from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
from openpyxl.worksheet.datavalidation import DataValidation  # type: ignore[import-untyped]

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.catalog.services import VariantInput, create_product, set_product_active
from apps.inventory.models import InventoryBalance
from apps.inventory.services import adjust_on_hand, set_opening_balance, update_inventory_settings
from apps.organizations.models import Organization, Warehouse

MAX_SPREADSHEET_BYTES = 5 * 1024 * 1024
MAX_SPREADSHEET_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_SPREADSHEET_ROWS = 2_000
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

BULK_SHEET = "Bulk update"
IMPORT_SHEET = "New products"

BULK_HEADERS = (
    "variant_id",
    "variant_version",
    "balance_version",
    "product_version",
    "product_name_ar",
    "product_is_active",
    "variant_name_ar",
    "sku",
    "barcode",
    "warehouse_code",
    "sale_price",
    "sale_currency",
    "offer_price",
    "purchase_cost_usd",
    "on_hand",
    "low_stock_threshold",
    "nearest_expiry_date",
)

IMPORT_HEADERS = (
    "product_slug",
    "category_slug",
    "brand_slug",
    "product_name_ar",
    "product_name_en",
    "product_description_ar",
    "product_description_en",
    "product_sort_order",
    "product_is_active",
    "variant_name_ar",
    "variant_name_en",
    "sku",
    "barcode",
    "unit",
    "unit_value",
    "sale_type",
    "sale_price",
    "sale_currency",
    "offer_price",
    "purchase_cost_usd",
    "variant_sort_order",
    "is_default",
    "is_active",
    "warehouse_code",
    "opening_quantity",
    "low_stock_threshold",
    "nearest_expiry_date",
)

REFERENCE_FILL = PatternFill("solid", fgColor="E2E8F0")
EDITABLE_FILL = PatternFill("solid", fgColor="DCFCE7")
REQUIRED_FILL = PatternFill("solid", fgColor="FEF3C7")
HEADER_FILL = PatternFill("solid", fgColor="173F35")
HEADER_FONT = Font(color="FFFFFF", bold=True)


@dataclass(slots=True)
class SpreadsheetRow:
    row_number: int
    values: dict[str, Any]


@dataclass(slots=True)
class RowResult:
    row_number: int
    status: str
    identifier: str = ""
    product_name: str = ""
    variant_name: str = ""
    warehouse_code: str = ""
    changes: list[dict[str, str | None]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "row_number": self.row_number,
            "status": self.status,
            "identifier": self.identifier,
            "product_name": self.product_name,
            "variant_name": self.variant_name,
            "warehouse_code": self.warehouse_code,
            "changes": self.changes,
            "errors": self.errors,
        }


@dataclass(slots=True)
class BulkPlanItem:
    result: RowResult
    variant: ProductVariant
    balance: InventoryBalance
    product_is_active: bool
    sale_price: Decimal
    sale_currency: str
    offer_price: Decimal | None
    purchase_cost_usd: Decimal
    on_hand: Decimal
    low_stock_threshold: Decimal
    nearest_expiry_date: date | None


@dataclass(slots=True)
class ImportRowData:
    row_number: int
    product_slug: str
    category: Category
    brand: Brand | None
    product_name_ar: str
    product_name_en: str
    product_description_ar: str
    product_description_en: str
    product_sort_order: int
    product_is_active: bool
    variant: VariantInput
    warehouse: Warehouse
    opening_quantity: Decimal
    low_stock_threshold: Decimal
    nearest_expiry_date: date | None


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _required_text(value: Any, field_name: str, *, max_length: int) -> str:
    result = _as_text(value)
    if not result:
        raise ValueError(f"{field_name} is required.")
    if len(result) > max_length:
        raise ValueError(f"{field_name} must be at most {max_length} characters.")
    return result


def _decimal(
    value: Any,
    field_name: str,
    *,
    decimal_places: int,
    max_integer_digits: int,
    minimum: Decimal,
    allow_blank: bool = False,
) -> Decimal | None:
    raw = _as_text(value)
    if not raw:
        if allow_blank:
            return None
        raise ValueError(f"{field_name} is required.")
    try:
        parsed = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if not parsed.is_finite():
        raise ValueError(f"{field_name} must be a finite number.")
    quantizer = Decimal(1).scaleb(-decimal_places)
    try:
        normalized = parsed.quantize(quantizer)
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} is too large.") from exc
    if parsed != normalized:
        raise ValueError(f"{field_name} supports at most {decimal_places} decimal places.")
    if normalized < minimum:
        raise ValueError(f"{field_name} must be at least {minimum}.")
    integer_digits = 1 if normalized == 0 else max(normalized.adjusted() + 1, 0)
    if integer_digits > max_integer_digits:
        raise ValueError(
            f"{field_name} supports at most {max_integer_digits} digits before the decimal point."
        )
    return normalized


def _integer(value: Any, field_name: str, *, default: int = 0) -> int:
    raw = _as_text(value)
    if not raw:
        return default
    try:
        parsed = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{field_name} must be a whole number.") from exc
    if parsed != parsed.to_integral_value() or parsed < 0:
        raise ValueError(f"{field_name} must be a non-negative whole number.")
    if parsed > 2_147_483_647:
        raise ValueError(f"{field_name} is too large.")
    return int(parsed)


def _boolean(value: Any, field_name: str, *, default: bool) -> bool:
    raw = _as_text(value).lower()
    if not raw:
        return default
    if raw in {"true", "1", "yes", "y", "نعم"}:
        return True
    if raw in {"false", "0", "no", "n", "لا"}:
        return False
    raise ValueError(f"{field_name} must be TRUE or FALSE.")


def _date(value: Any, field_name: str) -> date | None:
    if value is None or _as_text(value) == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(_as_text(value))
    except ValueError as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format.") from exc


def _choice(value: Any, field_name: str, choices: set[str]) -> str:
    normalized = _required_text(value, field_name, max_length=32)
    if normalized not in choices:
        raise ValueError(f"{field_name} must be one of: {', '.join(sorted(choices))}.")
    return normalized


def _display(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _safe_excel_text(value: Any) -> str:
    text = _as_text(value)
    if text.startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def _change(field_name: str, before: Any, after: Any) -> dict[str, str | None]:
    return {"field": field_name, "before": _display(before), "after": _display(after)}


def _style_sheet(
    worksheet: Any,
    headers: tuple[str, ...],
    *,
    editable_headers: set[str],
    required_headers: set[str] | None = None,
) -> None:
    required_headers = required_headers or set()
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
    worksheet.sheet_view.rightToLeft = False
    for index, header in enumerate(headers, start=1):
        cell = worksheet.cell(row=1, column=index, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        width = max(15, min(30, len(header) + 5))
        worksheet.column_dimensions[get_column_letter(index)].width = width
        body_fill = (
            REQUIRED_FILL
            if header in required_headers
            else EDITABLE_FILL
            if header in editable_headers
            else REFERENCE_FILL
        )
        for row in range(2, MAX_SPREADSHEET_ROWS + 2):
            body_cell = worksheet.cell(row=row, column=index)
            body_cell.fill = body_fill
            if header in {
                "variant_id",
                "variant_version",
                "balance_version",
                "product_version",
                "product_slug",
                "category_slug",
                "brand_slug",
                "sku",
                "barcode",
                "warehouse_code",
            }:
                body_cell.number_format = "@"
            elif header in {"sale_price", "offer_price"}:
                body_cell.number_format = "0.00"
            elif header == "purchase_cost_usd":
                body_cell.number_format = "0.0000"
            elif header in {
                "unit_value",
                "on_hand",
                "opening_quantity",
                "low_stock_threshold",
            }:
                body_cell.number_format = "0.000"
            elif header == "nearest_expiry_date":
                body_cell.number_format = "yyyy-mm-dd"


def _instructions_sheet(workbook: Workbook, lines: list[tuple[str, str]]) -> None:
    sheet = workbook.create_sheet("Instructions", 0)
    sheet.sheet_view.rightToLeft = True
    sheet.column_dimensions["A"].width = 32
    sheet.column_dimensions["B"].width = 115
    sheet.append(("العنصر", "التعليمات"))
    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for title, description in lines:
        sheet.append((title, description))
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")


def _workbook_bytes(workbook: Workbook) -> bytes:
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def build_bulk_update_workbook(organization: Organization) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = BULK_SHEET
    sheet.append(BULK_HEADERS)
    balances = (
        InventoryBalance.objects.filter(organization=organization)
        .select_related("variant", "variant__product", "warehouse")
        .order_by("variant__product__sort_order", "variant__sort_order", "warehouse__code")
    )
    for balance in balances:
        variant = balance.variant
        sheet.append(
            (
                str(variant.id),
                variant.updated_at.isoformat(),
                balance.updated_at.isoformat(),
                variant.product.updated_at.isoformat(),
                _safe_excel_text(variant.product.name_ar),
                variant.product.is_active,
                _safe_excel_text(variant.name_ar),
                _safe_excel_text(variant.sku),
                _safe_excel_text(variant.barcode),
                _safe_excel_text(balance.warehouse.code),
                variant.sale_price,
                variant.sale_currency,
                variant.offer_price,
                variant.purchase_cost_usd,
                balance.on_hand,
                balance.low_stock_threshold,
                balance.nearest_expiry_date,
            )
        )
    _style_sheet(
        sheet,
        BULK_HEADERS,
        editable_headers={
            "sale_price",
            "sale_currency",
            "offer_price",
            "purchase_cost_usd",
            "on_hand",
            "low_stock_threshold",
            "nearest_expiry_date",
            "product_is_active",
        },
    )
    currency_validation = DataValidation(type="list", formula1='"USD,SYP"', allow_blank=False)
    sheet.add_data_validation(currency_validation)
    currency_column = get_column_letter(BULK_HEADERS.index("sale_currency") + 1)
    currency_validation.add(f"{currency_column}2:{currency_column}{MAX_SPREADSHEET_ROWS + 1}")
    active_validation = DataValidation(type="list", formula1='"TRUE,FALSE"', allow_blank=False)
    sheet.add_data_validation(active_validation)
    active_column = get_column_letter(BULK_HEADERS.index("product_is_active") + 1)
    active_validation.add(f"{active_column}2:{active_column}{MAX_SPREADSHEET_ROWS + 1}")
    _instructions_sheet(
        workbook,
        [
            ("الاستخدام", "عدّل الخلايا الخضراء فقط، ثم ارفع الملف للمعاينة قبل الاعتماد."),
            (
                "الحماية",
                "الخلايا الرمادية معرّفات ونسخ سجلات. لا تعدلها؛ "
                "تمنع استبدال بيانات أحدث بملف قديم.",
            ),
            (
                "الكمية",
                "on_hand هي الكمية الفعلية الكلية. لا يمكن أن تقل عن الكمية المحجوزة في الطلبات.",
            ),
            ("سعر العرض", "اترك offer_price فارغًا لإزالة العرض، ويجب ألا يتجاوز سعر البيع."),
            ("الظهور", "استخدم TRUE لإظهار المنتج أو FALSE لإخفائه عن الزبائن."),
            ("الصلاحية", "استخدم YYYY-MM-DD أو اترك الخلية فارغة لمسح التاريخ المبسط."),
        ],
    )
    return _workbook_bytes(workbook)


def build_product_import_template(organization: Organization) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = IMPORT_SHEET
    sheet.append(IMPORT_HEADERS)
    _style_sheet(
        sheet,
        IMPORT_HEADERS,
        editable_headers=set(IMPORT_HEADERS),
        required_headers={
            "product_slug",
            "category_slug",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "unit",
            "unit_value",
            "sale_type",
            "sale_price",
            "sale_currency",
            "warehouse_code",
        },
    )
    validations = (
        ("unit", '"piece,box,kilogram,gram,liter"'),
        ("sale_type", '"unit,weight"'),
        ("sale_currency", '"USD,SYP"'),
        ("is_default", '"TRUE,FALSE"'),
        ("is_active", '"TRUE,FALSE"'),
        ("product_is_active", '"TRUE,FALSE"'),
    )
    for header, values in validations:
        validation = DataValidation(type="list", formula1=values, allow_blank=True)
        sheet.add_data_validation(validation)
        column = get_column_letter(IMPORT_HEADERS.index(header) + 1)
        validation.add(f"{column}2:{column}{MAX_SPREADSHEET_ROWS + 1}")

    categories = ", ".join(
        Category.objects.filter(organization=organization, is_active=True)
        .order_by("slug")
        .values_list("slug", flat=True)
    )
    brands = ", ".join(
        Brand.objects.filter(organization=organization, is_active=True)
        .order_by("slug")
        .values_list("slug", flat=True)
    )
    warehouses = ", ".join(
        Warehouse.objects.filter(organization=organization, is_active=True)
        .order_by("code")
        .values_list("code", flat=True)
    )
    _instructions_sheet(
        workbook,
        [
            (
                "الاستخدام",
                "كل صف يمثل خيار بيع واحدًا. كرر بيانات المنتج نفسها عند إضافة عدة أحجام للمنتج.",
            ),
            ("الأقسام المتاحة", categories or "لا توجد أقسام فعالة؛ أنشئ قسمًا أولًا."),
            ("العلامات المتاحة", brands or "يمكن ترك brand_slug فارغًا."),
            ("المستودعات المتاحة", warehouses or "لا يوجد مستودع فعال."),
            (
                "SKU / الباركود",
                "يجب إدخال واحد منهما على الأقل لكل خيار، ويجب ألا يكون مستخدمًا مسبقًا.",
            ),
            (
                "المنتج",
                "هذا القالب ينشئ منتجات جديدة فقط. الصور والخصائص مثل اللون والرائحة "
                "تضاف لاحقًا من شاشة المنتج.",
            ),
            ("القيم المنطقية", "استخدم TRUE أو FALSE. إن تركت is_active فارغًا فالقيمة TRUE."),
            (
                "الصلاحية",
                "استخدم YYYY-MM-DD. الكمية الافتتاحية وحد التنبيه يقبلان حتى ثلاث منازل عشرية.",
            ),
        ],
    )
    return _workbook_bytes(workbook)


def _read_rows(content: bytes, sheet_name: str, headers: tuple[str, ...]) -> list[SpreadsheetRow]:
    if not content:
        raise ValidationError({"file": "The Excel file is empty."})
    if len(content) > MAX_SPREADSHEET_BYTES:
        raise ValidationError({"file": "The Excel file must be 5 MB or smaller."})
    try:
        with ZipFile(BytesIO(content)) as archive:
            members = archive.infolist()
            uncompressed_size = sum(member.file_size for member in members)
            if len(members) > 200 or uncompressed_size > MAX_SPREADSHEET_UNCOMPRESSED_BYTES:
                raise ValidationError({"file": "The Excel file expands beyond the safe limit."})
    except BadZipFile as exc:
        raise ValidationError({"file": "Upload a valid .xlsx file."}) from exc
    try:
        workbook = load_workbook(
            BytesIO(content),
            read_only=True,
            data_only=True,
            keep_links=False,
        )
    except Exception as exc:
        raise ValidationError({"file": "Upload a valid .xlsx file."}) from exc
    if sheet_name not in workbook.sheetnames:
        raise ValidationError({"file": f"The workbook must contain a '{sheet_name}' sheet."})
    sheet = workbook[sheet_name]
    header_values = tuple(
        _as_text(cell.value) for cell in next(sheet.iter_rows(min_row=1, max_row=1))
    )
    if header_values[: len(headers)] != headers:
        raise ValidationError(
            {"file": "The spreadsheet columns do not match the latest template. Download it again."}
        )
    rows: list[SpreadsheetRow] = []
    for row_number, cells in enumerate(sheet.iter_rows(min_row=2), start=2):
        values = {header: cells[index].value for index, header in enumerate(headers)}
        if not any(_as_text(value) for value in values.values()):
            continue
        rows.append(SpreadsheetRow(row_number=row_number, values=values))
        if len(rows) > MAX_SPREADSHEET_ROWS:
            raise ValidationError(
                {"file": f"A spreadsheet can contain at most {MAX_SPREADSHEET_ROWS} data rows."}
            )
    workbook.close()
    if not rows:
        raise ValidationError({"file": "The spreadsheet does not contain any data rows."})
    return rows


def _bulk_plan(organization: Organization, content: bytes, *, lock: bool) -> list[BulkPlanItem]:
    rows = _read_rows(content, BULK_SHEET, BULK_HEADERS)
    variant_ids: list[UUID] = []
    invalid_ids: dict[int, str] = {}
    for row in rows:
        raw_id = _as_text(row.values["variant_id"])
        try:
            variant_ids.append(UUID(raw_id))
        except ValueError:
            invalid_ids[row.row_number] = "variant_id must be a valid UUID from the exported file."

    variants_query = ProductVariant.objects.filter(
        organization=organization,
        id__in=variant_ids,
    ).select_related("product")
    balances_query = InventoryBalance.objects.filter(
        organization=organization,
        variant_id__in=variant_ids,
    ).select_related("warehouse", "variant", "variant__product")
    if lock:
        variants_query = variants_query.select_for_update()
        balances_query = balances_query.select_for_update()
    variants = {variant.id: variant for variant in variants_query}
    balances = {(balance.variant_id, balance.warehouse.code): balance for balance in balances_query}
    items: list[BulkPlanItem] = []
    for row in rows:
        values = row.values
        result = RowResult(row_number=row.row_number, status="error")
        if row.row_number in invalid_ids:
            result.errors.append(invalid_ids[row.row_number])
            items.append(_empty_bulk_item(result))
            continue
        variant_id = UUID(_as_text(values["variant_id"]))
        result.identifier = str(variant_id)
        result.warehouse_code = _as_text(values["warehouse_code"])
        variant = variants.get(variant_id)
        if variant is None:
            result.errors.append("The variant does not exist in this organization.")
            items.append(_empty_bulk_item(result))
            continue
        result.product_name = variant.product.name_ar
        result.variant_name = variant.name_ar
        balance = balances.get((variant_id, result.warehouse_code))
        if balance is None:
            result.errors.append("The warehouse balance does not match this variant.")
            items.append(_empty_bulk_item(result, variant=variant))
            continue
        if _as_text(values["variant_version"]) != variant.updated_at.isoformat():
            result.errors.append(
                "The product price changed after this file was exported. Export a new file."
            )
        if _as_text(values["balance_version"]) != balance.updated_at.isoformat():
            result.errors.append(
                "The stock balance changed after this file was exported. Export a new file."
            )
        if _as_text(values["product_version"]) != variant.product.updated_at.isoformat():
            result.errors.append(
                "The product visibility changed after this file was exported. Export a new file."
            )
        try:
            product_is_active = _boolean(
                values["product_is_active"],
                "product_is_active",
                default=variant.product.is_active,
            )
            sale_price = _decimal(
                values["sale_price"],
                "sale_price",
                decimal_places=2,
                max_integer_digits=16,
                minimum=Decimal("0.01"),
            )
            sale_currency = _choice(
                values["sale_currency"],
                "sale_currency",
                {ProductVariant.Currency.USD, ProductVariant.Currency.SYP},
            )
            offer_price = _decimal(
                values["offer_price"],
                "offer_price",
                decimal_places=2,
                max_integer_digits=16,
                minimum=Decimal("0.01"),
                allow_blank=True,
            )
            purchase_cost = _decimal(
                values["purchase_cost_usd"],
                "purchase_cost_usd",
                decimal_places=4,
                max_integer_digits=14,
                minimum=Decimal("0"),
            )
            on_hand = _decimal(
                values["on_hand"],
                "on_hand",
                decimal_places=3,
                max_integer_digits=15,
                minimum=Decimal("0"),
            )
            threshold = _decimal(
                values["low_stock_threshold"],
                "low_stock_threshold",
                decimal_places=3,
                max_integer_digits=15,
                minimum=Decimal("0"),
            )
            expiry = _date(values["nearest_expiry_date"], "nearest_expiry_date")
            assert sale_price is not None
            assert purchase_cost is not None
            assert on_hand is not None
            assert threshold is not None
            if offer_price is not None and offer_price > sale_price:
                raise ValueError("offer_price cannot exceed sale_price.")
            if on_hand < balance.reserved:
                raise ValueError(
                    f"on_hand cannot be less than the reserved quantity ({balance.reserved})."
                )
        except ValueError as exc:
            result.errors.append(str(exc))
            sale_price = variant.sale_price
            sale_currency = variant.sale_currency
            offer_price = variant.offer_price
            purchase_cost = variant.purchase_cost_usd
            on_hand = balance.on_hand
            threshold = balance.low_stock_threshold
            expiry = balance.nearest_expiry_date
            product_is_active = variant.product.is_active

        comparisons = (
            ("product_is_active", variant.product.is_active, product_is_active),
            ("sale_price", variant.sale_price, sale_price),
            ("sale_currency", variant.sale_currency, sale_currency),
            ("offer_price", variant.offer_price, offer_price),
            ("purchase_cost_usd", variant.purchase_cost_usd, purchase_cost),
            ("on_hand", balance.on_hand, on_hand),
            ("low_stock_threshold", balance.low_stock_threshold, threshold),
            ("nearest_expiry_date", balance.nearest_expiry_date, expiry),
        )
        result.changes = [
            _change(field_name, before, after)
            for field_name, before, after in comparisons
            if before != after
        ]
        result.status = "error" if result.errors else "changed" if result.changes else "unchanged"
        items.append(
            BulkPlanItem(
                result=result,
                variant=variant,
                balance=balance,
                product_is_active=product_is_active,
                sale_price=sale_price,
                sale_currency=sale_currency,
                offer_price=offer_price,
                purchase_cost_usd=purchase_cost,
                on_hand=on_hand,
                low_stock_threshold=threshold,
                nearest_expiry_date=expiry,
            )
        )
    _validate_duplicate_bulk_targets(items)
    return items


def _empty_bulk_item(
    result: RowResult,
    *,
    variant: ProductVariant | None = None,
) -> BulkPlanItem:
    fallback_variant = variant or ProductVariant()
    return BulkPlanItem(
        result=result,
        variant=fallback_variant,
        balance=InventoryBalance(),
        product_is_active=False,
        sale_price=Decimal("0"),
        sale_currency="",
        offer_price=None,
        purchase_cost_usd=Decimal("0"),
        on_hand=Decimal("0"),
        low_stock_threshold=Decimal("0"),
        nearest_expiry_date=None,
    )


def _validate_duplicate_bulk_targets(items: list[BulkPlanItem]) -> None:
    price_targets: dict[UUID, tuple[Decimal, str, Decimal | None, Decimal]] = {}
    product_targets: dict[UUID, bool] = {}
    balance_targets: set[UUID] = set()
    for item in items:
        if item.result.errors or item.variant.pk is None or item.balance.pk is None:
            continue
        price_target = (
            item.sale_price,
            item.sale_currency,
            item.offer_price,
            item.purchase_cost_usd,
        )
        previous_price_target = price_targets.setdefault(item.variant.id, price_target)
        if previous_price_target != price_target:
            item.result.errors.append(
                "The same variant has conflicting price values in multiple rows."
            )
            item.result.status = "error"
        product_id = item.variant.product_id
        previous_product_target = product_targets.setdefault(
            product_id,
            item.product_is_active,
        )
        if previous_product_target != item.product_is_active:
            item.result.errors.append(
                "The same product has conflicting visibility values in multiple rows."
            )
            item.result.status = "error"
        if item.balance.id in balance_targets:
            item.result.errors.append("The same variant and warehouse appear more than once.")
            item.result.status = "error"
        balance_targets.add(item.balance.id)


def _bulk_response(items: list[BulkPlanItem], *, applied: bool = False) -> dict[str, Any]:
    results = [item.result.as_dict() for item in items]
    changed = [item for item in items if item.result.status == "changed"]
    return {
        "summary": {
            "total_rows": len(items),
            "changed_rows": len(changed),
            "unchanged_rows": sum(item.result.status == "unchanged" for item in items),
            "error_rows": sum(item.result.status == "error" for item in items),
            "price_changes": sum(
                any(
                    change["field"]
                    in {"sale_price", "sale_currency", "offer_price", "purchase_cost_usd"}
                    for change in item.result.changes
                )
                for item in changed
            ),
            "stock_changes": sum(
                any(
                    change["field"] in {"on_hand", "low_stock_threshold", "nearest_expiry_date"}
                    for change in item.result.changes
                )
                for item in changed
            ),
            "applied_rows": len(changed) if applied else 0,
        },
        "rows": results,
    }


def preview_bulk_update(organization: Organization, content: bytes) -> dict[str, Any]:
    return _bulk_response(_bulk_plan(organization, content, lock=False))


@transaction.atomic
def apply_bulk_update(
    organization: Organization,
    content: bytes,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> dict[str, Any]:
    normalized_reason = reason.strip()
    if len(normalized_reason) < 3:
        raise ValidationError({"reason": "Provide a reason of at least 3 characters."})
    if len(normalized_reason) > 500:
        raise ValidationError({"reason": "The reason must be at most 500 characters."})
    Organization.objects.select_for_update().get(pk=organization.pk)
    items = _bulk_plan(organization, content, lock=True)
    if any(item.result.errors for item in items):
        raise ValidationError(
            {"file": "The spreadsheet contains errors. Preview and fix it first."}
        )

    updated_variants: set[UUID] = set()
    updated_products: set[UUID] = set()
    for item in items:
        if item.result.status != "changed":
            continue
        if (
            item.variant.product_id not in updated_products
            and item.variant.product.is_active != item.product_is_active
        ):
            set_product_active(
                item.variant.product,
                is_active=item.product_is_active,
                performed_by=performed_by,
                audit_context=audit_context,
            )
            updated_products.add(item.variant.product_id)
        price_fields = {
            change["field"]
            for change in item.result.changes
            if change["field"]
            in {"sale_price", "sale_currency", "offer_price", "purchase_cost_usd"}
        }
        if price_fields and item.variant.id not in updated_variants:
            old_values = {
                "sale_price": item.variant.sale_price,
                "sale_currency": item.variant.sale_currency,
                "offer_price": item.variant.offer_price,
                "purchase_cost_usd": item.variant.purchase_cost_usd,
            }
            item.variant.sale_price = item.sale_price
            item.variant.sale_currency = item.sale_currency
            item.variant.offer_price = item.offer_price
            item.variant.purchase_cost_usd = item.purchase_cost_usd
            item.variant.full_clean()
            item.variant.save(
                update_fields=(
                    "sale_price",
                    "sale_currency",
                    "offer_price",
                    "purchase_cost_usd",
                    "updated_at",
                )
            )
            record_audit_event(
                organization=organization,
                actor=performed_by,
                action="catalog.variant.bulk_updated",
                resource_type="catalog.product_variant",
                resource_id=item.variant.id,
                old_values=old_values,
                new_values={
                    "sale_price": item.variant.sale_price,
                    "sale_currency": item.variant.sale_currency,
                    "offer_price": item.variant.offer_price,
                    "purchase_cost_usd": item.variant.purchase_cost_usd,
                },
                metadata={"reason": normalized_reason, "source": "excel"},
                context=audit_context,
            )
            updated_variants.add(item.variant.id)
        if item.balance.on_hand != item.on_hand:
            item.balance, _movement = adjust_on_hand(
                item.balance,
                new_on_hand=item.on_hand,
                reason=normalized_reason,
                performed_by=performed_by,
                audit_context=audit_context,
            )
        if (
            item.balance.low_stock_threshold != item.low_stock_threshold
            or item.balance.nearest_expiry_date != item.nearest_expiry_date
        ):
            item.balance = update_inventory_settings(
                item.balance,
                low_stock_threshold=item.low_stock_threshold,
                nearest_expiry_date=item.nearest_expiry_date,
                performed_by=performed_by,
                audit_context=audit_context,
            )
    return _bulk_response(items, applied=True)


def _parse_import_rows(
    organization: Organization,
    content: bytes,
) -> tuple[list[ImportRowData], list[RowResult]]:
    rows = _read_rows(content, IMPORT_SHEET, IMPORT_HEADERS)
    categories = {
        category.slug: category
        for category in Category.objects.filter(organization=organization, is_active=True)
    }
    brands = {
        brand.slug: brand
        for brand in Brand.objects.filter(organization=organization, is_active=True)
    }
    warehouses = {
        warehouse.code: warehouse
        for warehouse in Warehouse.objects.filter(organization=organization, is_active=True)
    }
    existing_slugs = set(
        Product.objects.filter(organization=organization).values_list("slug", flat=True)
    )
    existing_skus = set(
        ProductVariant.objects.filter(organization=organization)
        .exclude(sku="")
        .values_list("sku", flat=True)
    )
    existing_barcodes = set(
        ProductVariant.objects.filter(organization=organization)
        .exclude(barcode="")
        .values_list("barcode", flat=True)
    )
    parsed: list[ImportRowData] = []
    results: list[RowResult] = []
    seen_skus: dict[str, int] = {}
    seen_barcodes: dict[str, int] = {}
    product_signatures: dict[str, tuple[Any, ...]] = {}

    for row in rows:
        values = row.values
        result = RowResult(row_number=row.row_number, status="error")
        try:
            product_slug = _required_text(values["product_slug"], "product_slug", max_length=160)
            if product_slug != product_slug.lower() or not SLUG_PATTERN.fullmatch(product_slug):
                raise ValueError(
                    "product_slug must contain lowercase letters, numbers, and hyphens."
                )
            result.identifier = product_slug
            if product_slug in existing_slugs:
                raise ValueError(
                    "product_slug already exists. Use the bulk update workbook "
                    "for existing products."
                )
            category_slug = _required_text(values["category_slug"], "category_slug", max_length=120)
            category = categories.get(category_slug)
            if category is None:
                raise ValueError("category_slug does not match an active category.")
            brand_slug = _as_text(values["brand_slug"])
            brand = None
            if brand_slug:
                brand = brands.get(brand_slug)
                if brand is None:
                    raise ValueError("brand_slug does not match an active brand.")
            product_name_ar = _required_text(
                values["product_name_ar"], "product_name_ar", max_length=180
            )
            product_name_en = _required_text(
                values["product_name_en"], "product_name_en", max_length=180
            )
            result.product_name = product_name_ar
            description_ar = _as_text(values["product_description_ar"])
            description_en = _as_text(values["product_description_en"])
            product_sort_order = _integer(values["product_sort_order"], "product_sort_order")
            product_is_active = _boolean(
                values["product_is_active"],
                "product_is_active",
                default=True,
            )
            product_signature = (
                category.id,
                brand.id if brand else None,
                product_name_ar,
                product_name_en,
                description_ar,
                description_en,
                product_sort_order,
                product_is_active,
            )
            previous_signature = product_signatures.setdefault(product_slug, product_signature)
            if previous_signature != product_signature:
                raise ValueError(
                    "Rows with the same product_slug must repeat identical product information."
                )

            variant_name_ar = _required_text(
                values["variant_name_ar"], "variant_name_ar", max_length=180
            )
            variant_name_en = _required_text(
                values["variant_name_en"], "variant_name_en", max_length=180
            )
            result.variant_name = variant_name_ar
            sku = _as_text(values["sku"]).upper()
            barcode = _as_text(values["barcode"])
            if not sku and not barcode:
                raise ValueError("Enter at least one of sku or barcode.")
            if sku:
                if len(sku) > 80:
                    raise ValueError("sku must be at most 80 characters.")
                if sku in existing_skus:
                    raise ValueError("sku is already used by another variant.")
                if sku in seen_skus:
                    raise ValueError(f"sku is duplicated on row {seen_skus[sku]}.")
                seen_skus[sku] = row.row_number
            if barcode:
                if len(barcode) > 80:
                    raise ValueError("barcode must be at most 80 characters.")
                if barcode in existing_barcodes:
                    raise ValueError("barcode is already used by another variant.")
                if barcode in seen_barcodes:
                    raise ValueError(f"barcode is duplicated on row {seen_barcodes[barcode]}.")
                seen_barcodes[barcode] = row.row_number

            unit = _choice(
                values["unit"], "unit", {choice for choice, _label in ProductVariant.Unit.choices}
            )
            unit_value = _decimal(
                values["unit_value"],
                "unit_value",
                decimal_places=3,
                max_integer_digits=9,
                minimum=Decimal("0.001"),
            )
            sale_type = _choice(
                values["sale_type"],
                "sale_type",
                {choice for choice, _label in ProductVariant.SaleType.choices},
            )
            sale_price = _decimal(
                values["sale_price"],
                "sale_price",
                decimal_places=2,
                max_integer_digits=16,
                minimum=Decimal("0.01"),
            )
            sale_currency = _choice(
                values["sale_currency"],
                "sale_currency",
                {choice for choice, _label in ProductVariant.Currency.choices},
            )
            offer_price = _decimal(
                values["offer_price"],
                "offer_price",
                decimal_places=2,
                max_integer_digits=16,
                minimum=Decimal("0.01"),
                allow_blank=True,
            )
            purchase_cost = _decimal(
                values["purchase_cost_usd"],
                "purchase_cost_usd",
                decimal_places=4,
                max_integer_digits=14,
                minimum=Decimal("0"),
                allow_blank=True,
            )
            assert unit_value is not None
            assert sale_price is not None
            if offer_price is not None and offer_price > sale_price:
                raise ValueError("offer_price cannot exceed sale_price.")
            variant_sort_order = _integer(values["variant_sort_order"], "variant_sort_order")
            is_default = _boolean(values["is_default"], "is_default", default=False)
            is_active = _boolean(values["is_active"], "is_active", default=True)
            if is_default and not is_active:
                raise ValueError("A default variant must be active.")
            warehouse_code = _required_text(
                values["warehouse_code"], "warehouse_code", max_length=40
            ).upper()
            result.warehouse_code = warehouse_code
            warehouse = warehouses.get(warehouse_code)
            if warehouse is None:
                raise ValueError("warehouse_code does not match an active warehouse.")
            opening_quantity = _decimal(
                values["opening_quantity"],
                "opening_quantity",
                decimal_places=3,
                max_integer_digits=15,
                minimum=Decimal("0"),
                allow_blank=True,
            )
            low_stock_threshold = _decimal(
                values["low_stock_threshold"],
                "low_stock_threshold",
                decimal_places=3,
                max_integer_digits=15,
                minimum=Decimal("0"),
                allow_blank=True,
            )
            expiry = _date(values["nearest_expiry_date"], "nearest_expiry_date")
            variant = VariantInput(
                name_ar=variant_name_ar,
                name_en=variant_name_en,
                sku=sku,
                barcode=barcode,
                unit=unit,
                unit_value=unit_value,
                sale_type=sale_type,
                sale_price=sale_price,
                sale_currency=sale_currency,
                offer_price=offer_price,
                purchase_cost_usd=purchase_cost or Decimal("0.0000"),
                sort_order=variant_sort_order,
                is_default=is_default,
                is_active=is_active,
            )
            parsed.append(
                ImportRowData(
                    row_number=row.row_number,
                    product_slug=product_slug,
                    category=category,
                    brand=brand,
                    product_name_ar=product_name_ar,
                    product_name_en=product_name_en,
                    product_description_ar=description_ar,
                    product_description_en=description_en,
                    product_sort_order=product_sort_order,
                    product_is_active=product_is_active,
                    variant=variant,
                    warehouse=warehouse,
                    opening_quantity=opening_quantity or Decimal("0.000"),
                    low_stock_threshold=low_stock_threshold or Decimal("0.000"),
                    nearest_expiry_date=expiry,
                )
            )
            result.status = "ready"
        except ValueError as exc:
            result.errors.append(str(exc))
        results.append(result)

    grouped = defaultdict(list)
    for item in parsed:
        grouped[item.product_slug].append(item)
    for product_slug, items in grouped.items():
        defaults = [item for item in items if item.variant.is_default]
        active = [item for item in items if item.variant.is_active]
        group_error = ""
        if len(defaults) > 1:
            group_error = "A product can have only one default variant."
        elif not active:
            group_error = "A product must contain at least one active variant."
        if group_error:
            row_numbers = {item.row_number for item in items}
            for result in results:
                if result.row_number in row_numbers:
                    result.errors.append(group_error)
                    result.status = "error"
            parsed = [item for item in parsed if item.product_slug != product_slug]
    return parsed, results


def _import_response(
    parsed: list[ImportRowData],
    results: list[RowResult],
    *,
    applied_products: int = 0,
) -> dict[str, Any]:
    valid_slugs = {item.product_slug for item in parsed}
    return {
        "summary": {
            "total_rows": len(results),
            "ready_rows": sum(result.status == "ready" for result in results),
            "error_rows": sum(result.status == "error" for result in results),
            "new_products": len(valid_slugs),
            "new_variants": len(parsed),
            "applied_products": applied_products,
        },
        "rows": [result.as_dict() for result in results],
    }


def preview_product_import(organization: Organization, content: bytes) -> dict[str, Any]:
    parsed, results = _parse_import_rows(organization, content)
    return _import_response(parsed, results)


@transaction.atomic
def apply_product_import(
    organization: Organization,
    content: bytes,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> dict[str, Any]:
    Organization.objects.select_for_update().get(pk=organization.pk)
    parsed, results = _parse_import_rows(organization, content)
    if any(result.errors for result in results):
        raise ValidationError(
            {"file": "The spreadsheet contains errors. Preview and fix it first."}
        )
    grouped: dict[str, list[ImportRowData]] = defaultdict(list)
    for item in parsed:
        grouped[item.product_slug].append(item)

    for product_slug, items in grouped.items():
        first = items[0]
        product = create_product(
            organization=organization,
            category=first.category,
            brand=first.brand,
            name_ar=first.product_name_ar,
            name_en=first.product_name_en,
            slug=product_slug,
            description_ar=first.product_description_ar,
            description_en=first.product_description_en,
            sort_order=first.product_sort_order,
            variants=tuple(item.variant for item in items),
            performed_by=performed_by,
            audit_context=audit_context,
        )
        if not first.product_is_active:
            product = set_product_active(
                product,
                is_active=False,
                performed_by=performed_by,
                audit_context=audit_context,
            )
        variants_by_sku = {
            variant.sku: variant for variant in product.variants.all() if variant.sku
        }
        variants_by_barcode = {
            variant.barcode: variant for variant in product.variants.all() if variant.barcode
        }
        for item in items:
            variant = (
                variants_by_sku.get(item.variant.sku)
                if item.variant.sku
                else variants_by_barcode[item.variant.barcode]
            )
            if variant is None:
                raise ValidationError({"file": "Could not resolve an imported product variant."})
            balance = InventoryBalance.objects.select_for_update().get(
                organization=organization,
                warehouse=item.warehouse,
                variant=variant,
            )
            if item.opening_quantity > 0:
                set_opening_balance(
                    balance,
                    quantity=item.opening_quantity,
                    reason="Excel product import opening balance",
                    performed_by=performed_by,
                    audit_context=audit_context,
                )
                balance.refresh_from_db()
            if item.low_stock_threshold > 0 or item.nearest_expiry_date is not None:
                update_inventory_settings(
                    balance,
                    low_stock_threshold=item.low_stock_threshold,
                    nearest_expiry_date=item.nearest_expiry_date,
                    performed_by=performed_by,
                    audit_context=audit_context,
                )
    record_audit_event(
        organization=organization,
        actor=performed_by,
        action="catalog.products.excel_imported",
        resource_type="organizations.organization",
        resource_id=organization.id,
        new_values={"product_count": len(grouped), "variant_count": len(parsed)},
        metadata={"source": "excel", "imported_at": timezone.now().isoformat()},
        context=audit_context,
    )
    return _import_response(parsed, results, applied_products=len(grouped))
