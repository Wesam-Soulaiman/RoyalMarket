from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CategorySeed:
    slug: str
    name_ar: str
    name_en: str
    sort_order: int
    children: tuple["CategorySeed", ...] = ()


CATEGORY_SEEDS: tuple[CategorySeed, ...] = (
    CategorySeed(
        slug="groceries",
        name_ar="مواد غذائية",
        name_en="Groceries",
        sort_order=10,
        children=(
            CategorySeed("canned-food", "معلبات", "Canned Food", 10),
            CategorySeed("rice-and-grains", "أرز وحبوب", "Rice & Grains", 20),
            CategorySeed("oils-and-ghee", "زيوت وسمن", "Oils & Ghee", 30),
            CategorySeed("dairy-and-cheese", "ألبان وأجبان", "Dairy & Cheese", 40),
        ),
    ),
    CategorySeed(
        slug="fresh-produce",
        name_ar="خضار وفواكه",
        name_en="Fresh Produce",
        sort_order=20,
        children=(
            CategorySeed("vegetables", "خضار", "Vegetables", 10),
            CategorySeed("fruits", "فواكه", "Fruits", 20),
        ),
    ),
    CategorySeed(
        slug="beverages",
        name_ar="مشروبات",
        name_en="Beverages",
        sort_order=30,
        children=(
            CategorySeed("water", "مياه", "Water", 10),
            CategorySeed("juices", "عصائر", "Juices", 20),
            CategorySeed("soft-drinks", "مشروبات غازية", "Soft Drinks", 30),
        ),
    ),
    CategorySeed(
        slug="household-cleaning",
        name_ar="منظفات منزلية",
        name_en="Household Cleaning",
        sort_order=40,
        children=(
            CategorySeed("laundry", "غسيل الملابس", "Laundry", 10),
            CategorySeed("floor-cleaners", "منظفات الأرضيات", "Floor Cleaners", 20),
            CategorySeed(
                slug="kitchen-cleaning",
                name_ar="تنظيف المطبخ",
                name_en="Kitchen Cleaning",
                sort_order=30,
                children=(
                    CategorySeed(
                        slug="dishwashing",
                        name_ar="تنظيف الأطباق",
                        name_en="Dishwashing",
                        sort_order=10,
                        children=(
                            CategorySeed(
                                "dishwashing-liquids",
                                "سوائل الجلي",
                                "Dishwashing Liquids",
                                10,
                            ),
                        ),
                    ),
                ),
            ),
        ),
    ),
    CategorySeed(
        slug="personal-care",
        name_ar="العناية الشخصية",
        name_en="Personal Care",
        sort_order=50,
        children=(
            CategorySeed("hair-care", "العناية بالشعر", "Hair Care", 10),
            CategorySeed("soap-and-body", "الصابون والعناية بالجسم", "Soap & Body", 20),
            CategorySeed("oral-care", "العناية بالفم والأسنان", "Oral Care", 30),
        ),
    ),
)


def count_category_seeds(seeds: tuple[CategorySeed, ...] = CATEGORY_SEEDS) -> int:
    return sum(1 + count_category_seeds(seed.children) for seed in seeds)


@dataclass(frozen=True, slots=True)
class BrandSeed:
    slug: str
    name_ar: str
    name_en: str
    sort_order: int


BRAND_SEEDS: tuple[BrandSeed, ...] = (
    BrandSeed("noura", "نورا", "Noura", 10),
    BrandSeed("nestle", "نستله", "Nestlé", 20),
    BrandSeed("pepsi", "بيبسي", "Pepsi", 30),
    BrandSeed("coca-cola", "كوكا كولا", "Coca-Cola", 40),
    BrandSeed("almarai", "المراعي", "Almarai", 50),
    BrandSeed("durra", "الدرة", "Durra", 60),
    BrandSeed("indomie", "إندومي", "Indomie", 70),
    BrandSeed("ariel", "أريال", "Ariel", 80),
    BrandSeed("persil", "برسيل", "Persil", 90),
    BrandSeed("fairy", "فيري", "Fairy", 100),
    BrandSeed("dettol", "ديتول", "Dettol", 110),
    BrandSeed("pampers", "بامبرز", "Pampers", 120),
)


@dataclass(frozen=True, slots=True)
class ProductVariantSeed:
    name_ar: str
    name_en: str
    sku: str
    barcode: str
    unit: str
    unit_value: str
    sale_type: str
    sale_price: str
    sale_currency: str
    purchase_cost_usd: str
    sort_order: int = 0
    offer_price: str | None = None
    is_default: bool = False


@dataclass(frozen=True, slots=True)
class ProductSeed:
    slug: str
    category_slug: str
    brand_slug: str | None
    name_ar: str
    name_en: str
    description_ar: str
    description_en: str
    sort_order: int
    variants: tuple[ProductVariantSeed, ...]


PRODUCT_SEEDS: tuple[ProductSeed, ...] = (
    ProductSeed(
        slug="noura-dishwashing-liquid",
        category_slug="dishwashing-liquids",
        brand_slug="noura",
        name_ar="سائل جلي نورا",
        name_en="Noura Dishwashing Liquid",
        description_ar="سائل لتنظيف الأطباق متوفر بعدة أحجام.",
        description_en="Dishwashing liquid available in multiple sizes.",
        sort_order=10,
        variants=(
            ProductVariantSeed(
                "1 لتر",
                "1 Liter",
                "NOURA-DISH-1L",
                "6210000000001",
                "liter",
                "1",
                "unit",
                "15000",
                "SYP",
                "0.65",
                sort_order=10,
                is_default=True,
            ),
            ProductVariantSeed(
                "2 لتر",
                "2 Liters",
                "NOURA-DISH-2L",
                "6210000000002",
                "liter",
                "2",
                "unit",
                "27000",
                "SYP",
                "1.15",
                sort_order=20,
            ),
        ),
    ),
    ProductSeed(
        slug="pepsi-cola",
        category_slug="soft-drinks",
        brand_slug="pepsi",
        name_ar="بيبسي كولا",
        name_en="Pepsi Cola",
        description_ar="مشروب غازي بنكهة الكولا.",
        description_en="Cola-flavored soft drink.",
        sort_order=20,
        variants=(
            ProductVariantSeed(
                "330 مل",
                "330 ml",
                "PEPSI-330ML",
                "6210000000011",
                "liter",
                "0.330",
                "unit",
                "8000",
                "SYP",
                "0.25",
                sort_order=10,
                is_default=True,
            ),
            ProductVariantSeed(
                "1 لتر",
                "1 Liter",
                "PEPSI-1L",
                "6210000000012",
                "liter",
                "1",
                "unit",
                "14000",
                "SYP",
                "0.48",
                sort_order=20,
            ),
        ),
    ),
    ProductSeed(
        slug="almarai-full-fat-milk",
        category_slug="dairy-and-cheese",
        brand_slug="almarai",
        name_ar="حليب المراعي كامل الدسم",
        name_en="Almarai Full Fat Milk",
        description_ar="حليب كامل الدسم طويل الأجل.",
        description_en="Long-life full-fat milk.",
        sort_order=30,
        variants=(
            ProductVariantSeed(
                "1 لتر",
                "1 Liter",
                "ALMARAI-MILK-1L",
                "6210000000021",
                "liter",
                "1",
                "unit",
                "1.50",
                "USD",
                "1.05",
                is_default=True,
            ),
        ),
    ),
    ProductSeed(
        slug="indomie-chicken-noodles",
        category_slug="groceries",
        brand_slug="indomie",
        name_ar="إندومي بنكهة الدجاج",
        name_en="Indomie Chicken Noodles",
        description_ar="شعيرية سريعة التحضير بنكهة الدجاج.",
        description_en="Instant noodles with chicken flavor.",
        sort_order=40,
        variants=(
            ProductVariantSeed(
                "عبوة 75 غرام",
                "75 g Pack",
                "INDOMIE-CHICKEN-75G",
                "6210000000031",
                "gram",
                "75",
                "unit",
                "5000",
                "SYP",
                "0.16",
                is_default=True,
            ),
        ),
    ),
    ProductSeed(
        slug="ariel-laundry-powder",
        category_slug="laundry",
        brand_slug="ariel",
        name_ar="مسحوق غسيل أريال",
        name_en="Ariel Laundry Powder",
        description_ar="مسحوق غسيل للملابس البيضاء والملونة.",
        description_en="Laundry powder for whites and colors.",
        sort_order=50,
        variants=(
            ProductVariantSeed(
                "2 كيلوغرام",
                "2 Kilograms",
                "ARIEL-POWDER-2KG",
                "6210000000041",
                "kilogram",
                "2",
                "unit",
                "5.75",
                "USD",
                "4.20",
                is_default=True,
            ),
        ),
    ),
    ProductSeed(
        slug="red-apples",
        category_slug="fruits",
        brand_slug=None,
        name_ar="تفاح أحمر",
        name_en="Red Apples",
        description_ar="تفاح أحمر يباع بالوزن.",
        description_en="Red apples sold by weight.",
        sort_order=60,
        variants=(
            ProductVariantSeed(
                "1 كيلوغرام",
                "1 Kilogram",
                "APPLE-RED-KG",
                "",
                "kilogram",
                "1",
                "weight",
                "18000",
                "SYP",
                "0.70",
                is_default=True,
            ),
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class ProductOptionValueSeed:
    code: str
    name_ar: str
    name_en: str
    color_hex: str = ""
    sort_order: int = 0


@dataclass(frozen=True, slots=True)
class ProductOptionSeed:
    code: str
    name_ar: str
    name_en: str
    sort_order: int
    values: tuple[ProductOptionValueSeed, ...]
    variant_assignments: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class ProductOptionSetSeed:
    product_slug: str
    options: tuple[ProductOptionSeed, ...]


PRODUCT_OPTION_SET_SEEDS: tuple[ProductOptionSetSeed, ...] = (
    ProductOptionSetSeed(
        product_slug="noura-dishwashing-liquid",
        options=(
            ProductOptionSeed(
                code="scent",
                name_ar="الرائحة",
                name_en="Scent",
                sort_order=10,
                values=(
                    ProductOptionValueSeed("lemon", "ليمون", "Lemon", sort_order=10),
                    ProductOptionValueSeed("apple", "تفاح", "Apple", sort_order=20),
                ),
                variant_assignments=(
                    ("NOURA-DISH-1L", "lemon"),
                    ("NOURA-DISH-2L", "lemon"),
                ),
            ),
            ProductOptionSeed(
                code="color",
                name_ar="اللون",
                name_en="Color",
                sort_order=20,
                values=(
                    ProductOptionValueSeed(
                        "yellow",
                        "أصفر",
                        "Yellow",
                        color_hex="#FACC15",
                        sort_order=10,
                    ),
                    ProductOptionValueSeed(
                        "green",
                        "أخضر",
                        "Green",
                        color_hex="#22C55E",
                        sort_order=20,
                    ),
                ),
                variant_assignments=(
                    ("NOURA-DISH-1L", "yellow"),
                    ("NOURA-DISH-2L", "yellow"),
                ),
            ),
        ),
    ),
)
