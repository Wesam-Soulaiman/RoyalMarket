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
