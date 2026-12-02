import logging
from datetime import datetime
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import Category, Product
from apps.common.image_processing import (
    delete_storage_files,
    inspect_image_upload,
    replace_storage_file,
    webp_bytes,
)
from apps.organizations.models import Organization
from apps.promotions.cache import invalidate_banners_cache
from apps.promotions.models import MarketingBanner

logger = logging.getLogger(__name__)

BANNER_IMAGE_SIZES = {"desktop": 1920, "mobile": 900}


def _banner_values(banner: MarketingBanner) -> dict[str, object]:
    return {
        "title_ar": banner.title_ar,
        "title_en": banner.title_en,
        "target_type": banner.target_type,
        "target_category_id": (
            str(banner.target_category_id) if banner.target_category_id else None
        ),
        "target_product_id": str(banner.target_product_id) if banner.target_product_id else None,
        "external_url": banner.external_url,
        "starts_at": banner.starts_at.isoformat(),
        "ends_at": banner.ends_at.isoformat(),
        "sort_order": banner.sort_order,
        "is_active": banner.is_active,
        "status": banner.status,
    }


def _validate_actor(organization: Organization, employee: EmployeeProfile) -> None:
    if employee.organization_id != organization.id or not employee.is_active:
        raise ValidationError({"performed_by": "The employee is unavailable for this store."})


def _resolve_targets(
    organization: Organization,
    *,
    category_id: UUID | None,
    product_id: UUID | None,
) -> tuple[Category | None, Product | None]:
    category = None
    product = None
    if category_id is not None:
        category = Category.objects.filter(id=category_id, organization=organization).first()
        if category is None:
            raise ValidationError({"target_category_id": "The category was not found."})
    if product_id is not None:
        product = Product.objects.filter(id=product_id, organization=organization).first()
        if product is None:
            raise ValidationError({"target_product_id": "The product was not found."})
    return category, product


def _enqueue_processing(banner_id: UUID) -> None:
    from apps.promotions.tasks import process_marketing_banner_task

    try:
        process_marketing_banner_task.delay(str(banner_id))
    except Exception as exc:
        logger.exception(
            "promotions.marketing_banner.enqueue_failed",
            extra={"banner_id": str(banner_id)},
        )
        MarketingBanner.objects.filter(
            pk=banner_id,
            status=MarketingBanner.Status.PENDING,
        ).update(
            status=MarketingBanner.Status.FAILED,
            processing_error=f"Unable to enqueue image processing: {exc}"[:1000],
            updated_at=timezone.now(),
        )


@transaction.atomic
def save_marketing_banner(
    *,
    organization: Organization,
    performed_by: EmployeeProfile,
    title_ar: str,
    title_en: str,
    description_ar: str,
    description_en: str,
    button_label_ar: str,
    button_label_en: str,
    alt_text_ar: str,
    alt_text_en: str,
    target_type: str,
    target_category_id: UUID | None,
    target_product_id: UUID | None,
    external_url: str,
    background_color: str,
    text_color: str,
    starts_at: datetime,
    ends_at: datetime,
    sort_order: int,
    is_active: bool,
    image: UploadedFile | None = None,
    banner: MarketingBanner | None = None,
    audit_context: AuditContext | None = None,
) -> MarketingBanner:
    _validate_actor(organization, performed_by)
    category, product = _resolve_targets(
        organization,
        category_id=target_category_id,
        product_id=target_product_id,
    )
    creating = banner is None
    if creating:
        if image is None:
            raise ValidationError({"image": "A banner image is required."})
        saved = MarketingBanner(organization=organization, created_by=performed_by)
        old_values = None
        old_files: tuple[str, ...] = ()
    else:
        assert banner is not None
        saved = MarketingBanner.objects.select_for_update().get(
            id=banner.id,
            organization=organization,
        )
        old_values = _banner_values(saved)
        old_files = ()

    saved.title_ar = title_ar
    saved.title_en = title_en
    saved.description_ar = description_ar
    saved.description_en = description_en
    saved.button_label_ar = button_label_ar
    saved.button_label_en = button_label_en
    saved.alt_text_ar = alt_text_ar
    saved.alt_text_en = alt_text_en
    saved.target_type = target_type
    saved.target_category = category
    saved.target_product = product
    saved.external_url = external_url
    saved.background_color = background_color
    saved.text_color = text_color
    saved.starts_at = starts_at
    saved.ends_at = ends_at
    saved.sort_order = sort_order
    saved.is_active = is_active

    if image is not None:
        extension, mime_type, width, height = inspect_image_upload(
            image,
            max_bytes=settings.BANNER_IMAGE_MAX_BYTES,
            max_pixels=settings.BANNER_IMAGE_MAX_PIXELS,
        )
        if not creating:
            old_files = (
                saved.original.name,
                saved.desktop.name,
                saved.mobile.name,
            )
        saved.original.save(f"original{extension}", image, save=False)
        saved.desktop = ""
        saved.mobile = ""
        saved.mime_type = mime_type
        saved.file_size = int(image.size or 0)
        saved.original_width = width
        saved.original_height = height
        saved.desktop_width = 0
        saved.desktop_height = 0
        saved.mobile_width = 0
        saved.mobile_height = 0
        saved.status = MarketingBanner.Status.PENDING
        saved.processing_error = ""

    try:
        saved.full_clean()
        saved.save()
    except Exception:
        if image is not None and saved.original.name not in old_files:
            default_storage.delete(saved.original.name)
        raise

    action = (
        "promotions.marketing_banner.created" if creating else "promotions.marketing_banner.updated"
    )
    record_audit_event(
        organization=organization,
        actor=performed_by,
        action=action,
        resource_type="promotions.marketing_banner",
        resource_id=saved.id,
        old_values=old_values,
        new_values=_banner_values(saved),
        context=audit_context,
    )
    transaction.on_commit(lambda: invalidate_banners_cache(organization.id))
    if image is not None:
        new_original = saved.original.name
        stale_files = tuple(name for name in old_files if name and name != new_original)
        if stale_files:
            transaction.on_commit(lambda: delete_storage_files(stale_files))
        transaction.on_commit(lambda: _enqueue_processing(saved.id))
    return saved


def process_marketing_banner(banner_id: UUID | str) -> MarketingBanner:
    banner = MarketingBanner.objects.get(pk=banner_id)
    banner.status = MarketingBanner.Status.PROCESSING
    banner.processing_error = ""
    banner.save(update_fields=("status", "processing_error", "updated_at"))
    invalidate_banners_cache(banner.organization_id)

    try:
        with banner.original.open("rb") as original_file:
            source = ImageOps.exif_transpose(Image.open(original_file))
            source.load()
        base_path = f"organizations/{banner.organization_id}/marketing/banners/{banner.id}"
        updated_fields: list[str] = []
        for field_name, max_size in BANNER_IMAGE_SIZES.items():
            content, width, height = webp_bytes(
                source,
                max_size=max_size,
                quality=settings.BANNER_IMAGE_WEBP_QUALITY,
            )
            stored_name = replace_storage_file(f"{base_path}/{field_name}.webp", content)
            setattr(banner, field_name, stored_name)
            setattr(banner, f"{field_name}_width", width)
            setattr(banner, f"{field_name}_height", height)
            updated_fields.extend((field_name, f"{field_name}_width", f"{field_name}_height"))
        banner.status = MarketingBanner.Status.READY
        banner.processing_error = ""
        banner.save(update_fields=(*updated_fields, "status", "processing_error", "updated_at"))
    except Exception as exc:
        banner.status = MarketingBanner.Status.FAILED
        banner.processing_error = str(exc)[:1000]
        banner.save(update_fields=("status", "processing_error", "updated_at"))
        invalidate_banners_cache(banner.organization_id)
        raise
    invalidate_banners_cache(banner.organization_id)
    return banner


@transaction.atomic
def delete_marketing_banner(
    banner: MarketingBanner,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> None:
    locked = MarketingBanner.objects.select_for_update().get(
        id=banner.id,
        organization=banner.organization,
    )
    _validate_actor(locked.organization, performed_by)
    old_values = _banner_values(locked)
    file_names = (locked.original.name, locked.desktop.name, locked.mobile.name)
    banner_id = locked.id
    organization = locked.organization
    locked.delete()
    record_audit_event(
        organization=organization,
        actor=performed_by,
        action="promotions.marketing_banner.deleted",
        resource_type="promotions.marketing_banner",
        resource_id=banner_id,
        old_values=old_values,
        context=audit_context,
    )
    transaction.on_commit(lambda: delete_storage_files(file_names))
    transaction.on_commit(lambda: invalidate_banners_cache(organization.id))
