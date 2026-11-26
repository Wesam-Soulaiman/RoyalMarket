import hashlib
from argparse import ArgumentParser
from io import BytesIO, StringIO
from typing import Any

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from PIL import Image, ImageDraw

from apps.catalog.image_services import create_product_image
from apps.catalog.models import Product
from apps.organizations.models import Organization


def _placeholder_image(slug: str) -> SimpleUploadedFile:
    digest = hashlib.sha256(slug.encode()).digest()
    primary = (digest[0], digest[1], digest[2])
    secondary = (digest[3], digest[4], digest[5])
    image = Image.new("RGB", (1200, 1200), primary)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((120, 120, 1080, 1080), radius=120, fill=secondary)
    draw.rounded_rectangle((260, 260, 940, 940), radius=90, fill=(255, 255, 255))
    draw.ellipse((420, 420, 780, 780), fill=primary)
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return SimpleUploadedFile(
        f"{slug}.png",
        buffer.getvalue(),
        content_type="image/png",
    )


class Command(BaseCommand):
    help = "Create one generated demo image for every seeded product without replacing images."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug).first()
        if organization is None:
            raise CommandError(
                f"Organization '{organization_slug}' does not exist. "
                "Run bootstrap_store first or pass --organization-slug."
            )

        prerequisite_output = StringIO()
        call_command(
            "seed_products",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        created_count = 0
        existing_count = 0
        for product in Product.objects.filter(organization=organization).order_by("sort_order"):
            if product.images.exists():
                existing_count += 1
                continue
            create_product_image(
                product=product,
                upload=_placeholder_image(product.slug),
                alt_text_ar=product.name_ar,
                alt_text_en=product.name_en,
            )
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Product image seed complete for '{organization_slug}': "
                f"{created_count} created, {existing_count} already existed."
            )
        )
