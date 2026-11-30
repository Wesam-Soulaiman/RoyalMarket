# عقد كتالوج المنتجات

## نطاق الجزء الأول

يبني هذا الجزء الأساس الذي سيستخدمه المخزون وتطبيق الزبون والكاشير لاحقًا:

- المنتج الأساسي `Product`.
- خيارات البيع الفعلية `ProductVariant`.
- أسعار البيع والعرض بعملة USD أو SYP.
- تكلفة الشراء بالدولار.
- SKU وباركود مستقلان لكل خيار.
- البيع بالقطعة أو الوزن.
- الإخفاء وإعادة التفعيل بدل الحذف النهائي.
- البحث والفلترة وPagination من الخادم.

تبقى كميات المخزون والحجز والصلاحية ضمن وحدة المخزون التالية، حتى تبقى كل حركة كمية موثقة بحركة مخزون ولا تعدل مباشرة من كتالوج المنتجات.

## نموذج المنتج

يرتبط المنتج بـ:

- مؤسسة واحدة `Organization`.
- أدق قسم مناسب `Category`.
- علامة تجارية اختيارية `Brand`.
- خيار بيع فعلي واحد على الأقل.

يحمل المنتج الاسم والوصف بالعربية والإنجليزية، و`slug` فريدًا داخل المؤسسة، وترتيب العرض وحالة التفعيل.

## نموذج الخيار

يحمل كل `ProductVariant`:

- اسم الخيار بالعربية والإنجليزية.
- SKU اختياريًا وفريدًا داخل المؤسسة عند وجوده.
- باركود اختياريًا وفريدًا داخل المؤسسة عند وجوده.
- الوحدة: قطعة أو صندوق أو كيلوغرام أو غرام أو لتر.
- قيمة الوحدة باستخدام Decimal.
- نوع البيع: وحدة ثابتة أو وزن فعلي.
- سعر البيع وعملته الأصلية USD أو SYP.
- سعر العرض الاختياري من العملة نفسها ولا يتجاوز سعر البيع.
- تكلفة الشراء بالدولار.
- حالة التفعيل وترتيب العرض وعلامة الخيار الافتراضي.

لا يسمح بأن يصبح المنتج دون خيار فعال، ويوجد خيار افتراضي واحد فقط لكل منتج.

## عقد API

```text
GET   /api/v1/organizations/{organization_id}/catalog/products/
POST  /api/v1/organizations/{organization_id}/catalog/products/
GET   /api/v1/organizations/{organization_id}/catalog/products/{product_id}/
PATCH /api/v1/organizations/{organization_id}/catalog/products/{product_id}/
PUT   /api/v1/organizations/{organization_id}/catalog/products/{product_id}/status/
GET   /api/v1/organizations/{organization_id}/catalog/products/bulk-update/
POST  /api/v1/organizations/{organization_id}/catalog/products/bulk-update/
GET   /api/v1/organizations/{organization_id}/catalog/products/import/
POST  /api/v1/organizations/{organization_id}/catalog/products/import/
```

تقبل القائمة `page` و`page_size` و`search` و`category_id` و`brand_id` و`is_active`، وتعيد الغلاف القياسي:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": []
}
```

ينشئ `POST` المنتج وخياراته داخل معاملة واحدة. ويقبل `PATCH` قائمة خيارات كاملة أو جزئية؛ الخيار الذي يحمل `id` يحدث، والخيار دون `id` ينشأ، وعدم إرسال خيار موجود لا يحذفه.

يعيد `GET products/bulk-update/` ملفًا من البيانات الحالية مع إصدارات السجلات، ويستخدم `POST` الملف نفسه للمعاينة أو الاعتماد بحسب حقل `apply`. أما `GET products/import/` فيعيد قالب المنتجات الجديدة، ويعاينه أو يعتمده `POST`. تستخدم العمليتان `multipart/form-data`، ولا تنفذان كتابة جزئية عند وجود صف خاطئ. تتطلبان على الترتيب `products.bulk_update` و`products.import`.

## الأجزاء التالية داخل مرحلة المنتجات

- صور متعددة ومعالجتها عبر Celery إلى WebP بأحجام Thumbnail وCard وDetail.
- التخزين المتوافق مع MinIO/S3.
- الاستيراد والمعاينة من Excel والتحديث الجماعي.

## الجزء الثاني: الخصائص الديناميكية

تمثل الخصائص الاختلافات المنظمة بين خيارات المنتج، ولا تستخدم بدل الأقسام أو العلامات التجارية:

- `ProductOption`: خاصية تابعة لمنتج واحد، مثل الرائحة `scent` أو اللون `color`.
- `ProductOptionValue`: قيمة داخل الخاصية، مثل ليمون `lemon` أو أصفر `yellow`.
- `ProductVariantOptionValue`: اختيار قيمة واحدة من الخاصية لمتغير منتج محدد.

يبقى الحجم ممثلًا بواسطة `unit` و`unit_value` في متغير المنتج، ولا يكرر كخاصية ديناميكية. يمكن أن تحمل قيمة اللون رمزًا اختياريًا بصيغة Hex لاستخدامه لاحقًا في تطبيق الزبائن.

لكل خاصية وقيمة `code` ثابت وفريد ضمن نطاقها، وتستخدم واجهة الكتابة الاختيارات التالية حتى يمكن إنشاء الخصائص والقيم والمتغيرات داخل المعاملة نفسها:

```json
{
  "options": [
    {
      "code": "scent",
      "name_ar": "الرائحة",
      "name_en": "Scent",
      "is_required": true,
      "values": [
        {
          "code": "lemon",
          "name_ar": "ليمون",
          "name_en": "Lemon"
        }
      ]
    }
  ],
  "variants": [
    {
      "name_ar": "ليمون أصفر - 1 لتر",
      "option_selections": [
        { "option_code": "scent", "value_code": "lemon" },
        { "option_code": "color", "value_code": "yellow" }
      ]
    }
  ]
}
```

قواعد العقد:

- قيمة الخاصية تنتمي إلى خاصية واحدة وإلى المنتج والمؤسسة نفسيهما.
- لا يختار المتغير أكثر من قيمة للخاصية نفسها.
- كل متغير فعال يحدد قيمة لكل خاصية فعالة ومطلوبة.
- لا تستخدم قيمة مخفية عند إنشاء أو تفعيل متغير.
- عدم إرسال خاصية موجودة في `PATCH` لا يحذفها؛ الإخفاء صريح عبر `is_active=false` لحماية البيانات التاريخية.
- تعيد استجابة المنتج `options` المنظمة، وتعيد داخل كل متغير `option_selections` مع أكواد وأسماء الخاصية والقيمة.
