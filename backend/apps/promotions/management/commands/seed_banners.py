from datetime import timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from PIL import Image, ImageDraw

from apps.accounts.models import EmployeeProfile
from apps.organizations.models import Organization
from apps.promotions.banner_services import process_marketing_banner, save_marketing_banner
from apps.promotions.models import MarketingBanner


def _demo_banner_image() -> SimpleUploadedFile:
    image = Image.new("RGB", (1600, 620), "#DDF4EF")
    draw = ImageDraw.Draw(image)
    draw.ellipse((1110, -180, 1740, 450), fill="#96D9CC")
    draw.ellipse((1220, 250, 1680, 710), fill="#F5B544")
    draw.ellipse((980, 290, 1280, 590), fill="#FFFFFF")
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return SimpleUploadedFile(
        "royal-market-banner.png",
        buffer.getvalue(),
        content_type="image/png",
    )


class Command(BaseCommand):
    help = "Create an idempotent Royal Market storefront banner."

    def add_arguments(self, parser: object) -> None:
        parser.add_argument("--organization-slug", default="royal-market")  # type: ignore[attr-defined]

    def handle(self, *args: object, **options: object) -> None:
        slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=slug, is_active=True).first()
        if organization is None:
            raise CommandError(f"Active organization '{slug}' was not found.")
        employee = (
            EmployeeProfile.objects.filter(organization=organization, is_active=True)
            .select_related("user")
            .order_by("created_at", "id")
            .first()
        )
        if employee is None:
            raise CommandError("Create an active employee before seeding marketing banners.")

        banner = MarketingBanner.objects.filter(
            organization=organization,
            title_en="Fresh groceries delivered fast",
        ).first()
        created = banner is None
        if banner is None:
            now = timezone.now()
            banner = save_marketing_banner(
                organization=organization,
                performed_by=employee,
                title_ar="احتياجات بيتك تصل إليك بسرعة",
                title_en="Fresh groceries delivered fast",
                description_ar="تسوّق منتجاتك اليومية واستلم طلبك داخل البلدة.",
                description_en="Shop your daily essentials and receive your order across town.",
                button_label_ar="شاهد عروض اليوم",
                button_label_en="See today's offers",
                alt_text_ar="عرض رويال ماركت للتوصيل السريع",
                alt_text_en="Royal Market fast delivery offer",
                target_type=MarketingBanner.TargetType.OFFERS,
                target_category_id=None,
                target_product_id=None,
                external_url="",
                background_color="#DDF4EF",
                text_color="#173E3A",
                starts_at=now - timedelta(days=1),
                ends_at=now + timedelta(days=365),
                sort_order=10,
                is_active=True,
                image=_demo_banner_image(),
            )
            process_marketing_banner(banner.id)

        self.stdout.write(
            self.style.SUCCESS(
                f"Marketing banners ready for '{slug}': {1 if created else 0} created."
            )
        )
