from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_FORMATS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}


def inspect_image_upload(
    upload: UploadedFile,
    *,
    max_bytes: int,
    max_pixels: int,
) -> tuple[str, str, int, int]:
    if upload.size is None or upload.size <= 0:
        raise ValidationError({"image": "The image file is empty."})
    if upload.size > max_bytes:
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
    if width <= 0 or height <= 0 or width * height > max_pixels:
        raise ValidationError({"image": "The image dimensions are not supported."})
    extension, mime_type = ALLOWED_IMAGE_FORMATS[image_format]
    return extension, mime_type, width, height


def webp_bytes(source: Image.Image, *, max_size: int, quality: int) -> tuple[bytes, int, int]:
    output = source.copy()
    output.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
    if output.mode not in {"RGB", "RGBA"}:
        output = output.convert("RGBA" if "transparency" in output.info else "RGB")
    buffer = BytesIO()
    output.save(buffer, format="WEBP", quality=quality, method=6)
    return buffer.getvalue(), output.width, output.height


def replace_storage_file(name: str, content: bytes) -> str:
    if default_storage.exists(name):
        default_storage.delete(name)
    return default_storage.save(name, ContentFile(content))


def delete_storage_files(file_names: list[str] | tuple[str, ...]) -> None:
    for file_name in file_names:
        if file_name:
            default_storage.delete(file_name)
