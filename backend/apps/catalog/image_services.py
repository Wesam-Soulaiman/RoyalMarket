import logging
from collections.abc import Iterable
from io import BytesIO
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import Product, ProductImage

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_FORMATS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}
IMAGE_SIZES = {
    "thumbnail": 320,
    "card": 720,
    "detail": 1200,
}


def _image_values(image: ProductImage) -> dict[str, object]:
    return {
        "product_id": str(image.product_id),
        "sort_order": image.sort_order,
        "is_primary": image.is_primary,
        "status": image.status,
        "alt_text_ar": image.alt_text_ar,
        "alt_text_en": image.alt_text_en,
    }


def _inspect_upload(upload: UploadedFile) -> tuple[str, str, int, int]:
    if upload.size is None or upload.size <= 0:
        raise ValidationError({"image": "The image file is empty."})
    if upload.size > settings.PRODUCT_IMAGE_MAX_BYTES:
        raise ValidationError({"image": "The image exceeds the maximum allowed size."})

    try:
        upload.seek(0)
        with Image.open(upload) as source:
            image_format = (source.format or "").upper()
            width, height = source.size
            source.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValidationError({"image": "Upload a valid JPEG, PNG, or WebP image."}) from exc
    finally:
        upload.seek(0)

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError({"image": "Only JPEG, PNG, and WebP images are supported."})
    if width <= 0 or height <= 0 or width * height > settings.PRODUCT_IMAGE_MAX_PIXELS:
        raise ValidationError({"image": "The image dimensions are not supported."})
    extension, mime_type = ALLOWED_IMAGE_FORMATS[image_format]
    return extension, mime_type, width, height


def _enqueue_processing(image_id: UUID) -> None:
    from apps.catalog.tasks import process_product_image_task

    try:
        process_product_image_task.delay(str(image_id))
    except Exception as exc:
        logger.exception("catalog.product_image.enqueue_failed", extra={"image_id": str(image_id)})
        ProductImage.objects.filter(
            pk=image_id,
            status=ProductImage.Status.PENDING,
        ).update(
            status=ProductImage.Status.FAILED,
            processing_error=f"Unable to enqueue image processing: {exc}"[:1000],
            updated_at=timezone.now(),
        )


@transaction.atomic
def create_product_image(
    *,
    product: Product,
    upload: UploadedFile,
    alt_text_ar: str = "",
    alt_text_en: str = "",
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> ProductImage:
    extension, mime_type, width, height = _inspect_upload(upload)
    locked_product = Product.objects.select_for_update().get(pk=product.pk)
    if performed_by is not None and performed_by.organization_id != locked_product.organization_id:
        raise ValidationError(
            {"performed_by": "The employee must belong to the same organization."}
        )

    existing_images = ProductImage.objects.filter(product=locked_product)
    next_sort_order = (existing_images.aggregate(value=Max("sort_order"))["value"] or 0) + 10
    image = ProductImage(
        organization=locked_product.organization,
        product=locked_product,
        alt_text_ar=alt_text_ar,
        alt_text_en=alt_text_en,
        mime_type=mime_type,
        file_size=int(upload.size or 0),
        original_width=width,
        original_height=height,
        sort_order=next_sort_order,
        is_primary=not existing_images.exists(),
    )
    image.original.save(f"original{extension}", upload, save=False)
    try:
        image.full_clean()
        image.save(force_insert=True)
    except Exception:
        if image.original.name:
            default_storage.delete(image.original.name)
        raise

    record_audit_event(
        organization=image.organization,
        actor=performed_by,
        action="catalog.product_image.created",
        resource_type="catalog.product_image",
        resource_id=image.id,
        new_values=_image_values(image),
        context=audit_context,
    )
    transaction.on_commit(lambda: _enqueue_processing(image.id))
    return image


def _webp_bytes(source: Image.Image, max_size: int) -> tuple[bytes, int, int]:
    output = source.copy()
    output.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
    if output.mode not in {"RGB", "RGBA"}:
        output = output.convert("RGBA" if "transparency" in output.info else "RGB")
    buffer = BytesIO()
    output.save(
        buffer,
        format="WEBP",
        quality=settings.PRODUCT_IMAGE_WEBP_QUALITY,
        method=6,
    )
    return buffer.getvalue(), output.width, output.height


def _replace_storage_file(name: str, content: bytes) -> str:
    if default_storage.exists(name):
        default_storage.delete(name)
    return default_storage.save(name, ContentFile(content))


def process_product_image(image_id: UUID | str) -> ProductImage:
    image = ProductImage.objects.get(pk=image_id)
    image.status = ProductImage.Status.PROCESSING
    image.processing_error = ""
    image.save(update_fields=("status", "processing_error", "updated_at"))

    try:
        with image.original.open("rb") as original_file:
            source = ImageOps.exif_transpose(Image.open(original_file))
            source.load()

        base_path = (
            f"organizations/{image.organization_id}/products/{image.product_id}/images/{image.id}"
        )
        updated_fields: list[str] = []
        for field_name, max_size in IMAGE_SIZES.items():
            content, width, height = _webp_bytes(source, max_size)
            stored_name = _replace_storage_file(f"{base_path}/{field_name}.webp", content)
            setattr(image, field_name, stored_name)
            setattr(image, f"{field_name}_width", width)
            setattr(image, f"{field_name}_height", height)
            updated_fields.extend((field_name, f"{field_name}_width", f"{field_name}_height"))

        image.status = ProductImage.Status.READY
        image.processing_error = ""
        image.save(update_fields=(*updated_fields, "status", "processing_error", "updated_at"))
    except Exception as exc:
        image.status = ProductImage.Status.FAILED
        image.processing_error = str(exc)[:1000]
        image.save(update_fields=("status", "processing_error", "updated_at"))
        raise
    return image


@transaction.atomic
def update_product_image(
    image: ProductImage,
    *,
    alt_text_ar: str | None = None,
    alt_text_en: str | None = None,
    sort_order: int | None = None,
    make_primary: bool = False,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> ProductImage:
    Product.objects.select_for_update().only("id").get(pk=image.product_id)
    locked = ProductImage.objects.select_for_update().get(pk=image.pk)
    old_values = _image_values(locked)
    if performed_by is not None and performed_by.organization_id != locked.organization_id:
        raise ValidationError(
            {"performed_by": "The employee must belong to the same organization."}
        )
    if make_primary and not locked.is_primary:
        ProductImage.objects.filter(product=locked.product, is_primary=True).update(
            is_primary=False
        )
        locked.is_primary = True
    if alt_text_ar is not None:
        locked.alt_text_ar = alt_text_ar
    if alt_text_en is not None:
        locked.alt_text_en = alt_text_en
    if sort_order is not None:
        locked.sort_order = sort_order
    locked.full_clean()
    locked.save(
        update_fields=(
            "alt_text_ar",
            "alt_text_en",
            "sort_order",
            "is_primary",
            "updated_at",
        )
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="catalog.product_image.updated",
        resource_type="catalog.product_image",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_image_values(locked),
        context=audit_context,
    )
    return locked


@transaction.atomic
def reorder_product_images(
    product: Product,
    *,
    image_ids: Iterable[UUID],
    primary_image_id: UUID | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> list[ProductImage]:
    locked_product = Product.objects.select_for_update().get(pk=product.pk)
    if performed_by is not None and performed_by.organization_id != locked_product.organization_id:
        raise ValidationError(
            {"performed_by": "The employee must belong to the same organization."}
        )
    images = list(ProductImage.objects.select_for_update().filter(product=locked_product))
    requested_ids = list(image_ids)
    if len(requested_ids) != len(set(requested_ids)):
        raise ValidationError({"image_ids": "Image IDs cannot be repeated."})
    if set(requested_ids) != {image.id for image in images}:
        raise ValidationError({"image_ids": "Submit every image of this product exactly once."})
    if primary_image_id is not None and primary_image_id not in set(requested_ids):
        raise ValidationError({"primary_image_id": "The primary image must belong to the product."})

    images_by_id = {image.id: image for image in images}
    if primary_image_id is not None:
        ProductImage.objects.filter(product=locked_product, is_primary=True).update(
            is_primary=False
        )
    for index, image_id in enumerate(requested_ids, start=1):
        image = images_by_id[image_id]
        image.sort_order = index * 10
        if primary_image_id is not None:
            image.is_primary = image.id == primary_image_id
        image.save(update_fields=("sort_order", "is_primary", "updated_at"))

    record_audit_event(
        organization=locked_product.organization,
        actor=performed_by,
        action="catalog.product_images.reordered",
        resource_type="catalog.product",
        resource_id=locked_product.id,
        new_values={
            "image_ids": [str(image_id) for image_id in requested_ids],
            "primary_image_id": str(primary_image_id) if primary_image_id else None,
        },
        context=audit_context,
    )
    return [images_by_id[image_id] for image_id in requested_ids]


def _delete_storage_files(file_names: Iterable[str]) -> None:
    for file_name in file_names:
        if file_name:
            default_storage.delete(file_name)


@transaction.atomic
def delete_product_image(
    image: ProductImage,
    *,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> None:
    Product.objects.select_for_update().only("id").get(pk=image.product_id)
    locked = ProductImage.objects.select_for_update().get(pk=image.pk)
    if performed_by is not None and performed_by.organization_id != locked.organization_id:
        raise ValidationError(
            {"performed_by": "The employee must belong to the same organization."}
        )
    product = locked.product
    old_values = _image_values(locked)
    file_names = [
        locked.original.name,
        locked.thumbnail.name,
        locked.card.name,
        locked.detail.name,
    ]
    was_primary = locked.is_primary
    image_id = locked.id
    locked.delete()
    if was_primary:
        replacement = (
            ProductImage.objects.filter(product=product)
            .order_by("sort_order", "created_at", "id")
            .first()
        )
        if replacement is not None:
            replacement.is_primary = True
            replacement.save(update_fields=("is_primary", "updated_at"))
    record_audit_event(
        organization=product.organization,
        actor=performed_by,
        action="catalog.product_image.deleted",
        resource_type="catalog.product_image",
        resource_id=image_id,
        old_values=old_values,
        context=audit_context,
    )
    transaction.on_commit(lambda: _delete_storage_files(file_names))
