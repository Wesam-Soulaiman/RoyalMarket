# معايير الكود والمعمارية لنظام RoyalMarket

> **نوع الوثيقة:** Coding Standards & Architecture Guidelines  
> **الإصدار:** 1.0  
> **تاريخ التحديث:** 2026-11-20  
> **وثيقة المتطلبات:** [REQUIREMENTS.md](./REQUIREMENTS.md)  
> **المتطلبات غير الوظيفية:** [NON_FUNCTIONAL_REQUIREMENTS.md](./NON_FUNCTIONAL_REQUIREMENTS.md)

---

## 1. الغرض

تحدد هذه الوثيقة قواعد تنظيم وكتابة واختبار وتشغيل الكود. الهدف هو حماية قواعد المخزون والأموال والصلاحيات، وتسهيل صيانة النظام وتوسيعه وتحويله إلى SaaS مستقبلًا.

هذه الوثيقة ملزمة لجميع أجزاء المشروع:

- Django Backend.
- تطبيق الزبائن Next.js.
- لوحة الإدارة React.
- واجهة الكاشير.
- واجهة التوصيل.
- قاعدة البيانات.
- المهام الخلفية والتكاملات.

---

## 2. المبادئ الأساسية

1. **Backend هو مصدر الحقيقة:** لا تعتمد الأسعار والمخزون والصلاحيات النهائية على حسابات الواجهة.
2. **سلامة البيانات أهم من الاختصار:** عمليات المخزون والمال تستخدم Transactions وConstraints.
3. **لا تستخدم Float للأموال أو الأوزان:** تستخدم Decimal وقيم ثابتة الوحدات.
4. **كل عملية تجارية ضمن مؤسسة:** لا يوجد استعلام تجاري بلا Tenant Context.
5. **قواعد العمل داخل Services:** لا توضع داخل Views أو React Components.
6. **السجلات التاريخية لا تحذف:** تصحح بعملية عكسية موثقة.
7. **العمليات الحساسة قابلة لإعادة المحاولة:** تستخدم Idempotency.
8. **الكود الواضح أفضل من التجريد المبكر:** لا تبنى طبقات أو Microservices بلا حاجة فعلية.
9. **الاختبارات جزء من الوظيفة:** لا تعتبر القاعدة التجارية مكتملة دون اختبارات.
10. **الأمان يطبق في الخادم:** لا يعد إخفاء زر في الواجهة صلاحية.

---

## 3. المعمارية العامة

يستخدم النظام **Modular Monolith** في Backend مع واجهات منفصلة تشترك في عقد API موحد.

```text
Customer Storefront ─┐
Admin Dashboard ─────┤
POS ─────────────────┼── REST API ── Domain Services ── PostgreSQL
Driver PWA ──────────┤                    │
                     │                    ├── Redis / Celery
                     │                    ├── Object Storage
                     │                    └── Push Notifications
```

لا تستخدم Microservices في الإصدار الأول. يمكن فصل وحدة لاحقًا فقط عند وجود سبب واضح مثل حجم، استقلال نشر، أو عزل تشغيلي.

---

## 4. هيكل المستودع المقترح

```text
RoyalMarket/
├── backend/
│   ├── config/
│   ├── apps/
│   │   ├── common/
│   │   ├── tenancy/
│   │   ├── accounts/
│   │   ├── catalog/
│   │   ├── pricing/
│   │   ├── inventory/
│   │   ├── procurement/
│   │   ├── orders/
│   │   ├── delivery/
│   │   ├── promotions/
│   │   ├── pos/
│   │   ├── payments/
│   │   ├── notifications/
│   │   ├── reports/
│   │   └── audit/
│   ├── tests/
│   └── manage.py
├── frontend/
│   ├── storefront/
│   ├── admin-dashboard/
│   ├── pos/
│   └── driver/
├── packages/
│   ├── api-client/
│   ├── ui/
│   ├── i18n/
│   └── shared-config/
├── infra/
├── docs/
├── docker-compose.yml
└── README.md
```

لا تنقل Models من مجالات مختلفة إلى تطبيق عام واحد. يكون كل مجال مسؤولًا عن بياناته وقواعده.

---

## 5. طبقات Django

### 5.1 Models

مسؤولة عن:

- شكل البيانات.
- العلاقات.
- Database Constraints.
- الفهارس.
- السلوك البسيط المرتبط بالكيان نفسه.

لا تحتوي Model على سير عمل طويل يعبر عدة وحدات.

### 5.2 Services

مسؤولة عن أوامر العمل التي تغير الحالة، مثل:

- `create_order()`
- `accept_order()`
- `complete_picking()`
- `reserve_stock()`
- `receive_purchase()`
- `complete_pos_sale()`
- `create_return()`
- `close_cash_shift()`

### 5.3 Selectors

مسؤولة عن استعلامات القراءة المعقدة والقوائم والتقارير، مثل:

- `list_available_products()`
- `get_order_details()`
- `get_low_stock_variants()`
- `get_sales_summary()`

### 5.4 Serializers

مسؤولة عن:

- التحقق من شكل مدخلات API.
- تحويل البيانات إلى JSON.
- أخطاء الحقول البسيطة.

لا تنفذ Serializer حجز مخزون أو إنشاء فاتورة أو حساب أرباح.

### 5.5 Views

تكون رفيعة:

1. تقرأ الطلب.
2. تتحقق من المصادقة والصلاحية.
3. تحول المدخل إلى Command أو DTO.
4. تستدعي Service أو Selector.
5. تعيد الاستجابة.

```python
class OrderCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        command = OrderCreateCommand.from_request(request)
        order = create_order(command=command, actor=request.user)
        return Response(OrderSerializer(order).data, status=201)
```

### 5.6 Tasks

تستخدم للعمليات التي لا يجب أن تعطل طلب HTTP:

- إرسال Push Notifications.
- تصدير التقارير.
- استيراد Excel الكبير.
- معالجة الصور.
- إعادة محاولة التكاملات الخارجية.
- التنظيف الدوري والتنبيهات.

المهمة الخلفية تستقبل IDs وبيانات بسيطة، ولا تستقبل Model Object مسلسلة.

---

## 6. قواعد تسمية Python وDjango

- الملفات والدوال والمتغيرات: `snake_case`.
- الأصناف: `PascalCase`.
- الثوابت: `UPPER_SNAKE_CASE`.
- أسماء Services تبدأ بفعل واضح.
- أسماء Selectors تصف البيانات المعادة.
- تجنب الاختصارات غير الواضحة.
- استخدم أسماء المجال التجاري نفسها الموجودة في المتطلبات.

أمثلة:

```python
reserve_stock()
release_stock_reservation()
complete_order_picking()
calculate_weighted_average_cost()
list_available_product_variants()
```

لا تستخدم أسماء عامة مثل:

```python
process()
handle_data()
do_action()
manager2()
utils.py  # للمنطق التجاري غير المحدد
```

---

## 7. النموذج الأساسي وعزل المؤسسات

### 7.1 نموذج توضيحي

```python
import uuid

from django.db import models


class TenantModel(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    organization = models.ForeignKey(
        "tenancy.Organization",
        on_delete=models.PROTECT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
```

### 7.2 القواعد

- كل جدول تجاري يحدد علاقته بالمؤسسة صراحة.
- لا يقبل `organization` قيمة فارغة في السجلات التجارية.
- تستخرج المؤسسة الحالية من سياق مصادق وموثوق، لا من قيمة يرسلها المستخدم بحرية.
- يمنع استخدام `Model.objects.get(id=...)` لسجل Tenant دون شرط المؤسسة.
- لا يحمل Task خلفي بيانات مؤسسة ضمنية؛ يمرر `organization_id` صراحة.
- تتضمن Cache Keys معرف المؤسسة.
- تحفظ الملفات داخل مسار يحتوي على معرف المؤسسة.

مثال استعلام صحيح:

```python
product = Product.objects.get(
    id=product_id,
    organization=current_organization,
)
```

مثال غير مقبول:

```python
product = Product.objects.get(id=product_id)
```

### 7.3 القيود الفريدة

```python
class Meta:
    constraints = [
        models.UniqueConstraint(
            fields=["organization", "barcode"],
            name="unique_variant_barcode_per_organization",
        ),
    ]
```

---

## 8. الأموال والعملات

### 8.1 ممنوع استخدام Float

```python
# غير مقبول
price = 0.1 + 0.2
```

```python
# مقبول
from decimal import Decimal

price = Decimal("0.1") + Decimal("0.2")
```

### 8.2 التحويل إلى الليرة

```python
from decimal import Decimal


class UnsupportedCurrencyError(ValueError):
    pass


def convert_to_syp(
    *,
    amount: Decimal,
    currency: str,
    usd_to_syp_rate: Decimal,
) -> Decimal:
    if currency == "SYP":
        return amount

    if currency == "USD":
        return amount * usd_to_syp_rate

    raise UnsupportedCurrencyError(currency)
```

### 8.3 حقول قاعدة البيانات

```python
sale_price = models.DecimalField(
    max_digits=18,
    decimal_places=4,
)

exchange_rate = models.DecimalField(
    max_digits=18,
    decimal_places=4,
)

final_price_syp = models.DecimalField(
    max_digits=18,
    decimal_places=2,
)
```

### 8.4 Snapshot

يجب أن يحفظ `OrderItem` و`InvoiceItem`:

- السعر الأصلي.
- العملة الأصلية.
- سعر الصرف وقت العملية.
- السعر النهائي بالليرة.
- الخصم.
- التكلفة بالدولار وقت البيع.
- اسم المنتج والخيار والوحدة وقت البيع عند الحاجة.

لا يعاد حساب فاتورة قديمة من السعر الحالي للمنتج.

### 8.5 التقريب

- توجد سياسة مركزية للتقريب.
- لا تنفذ كل واجهة تقريبًا مختلفًا.
- تطبق سياسة التقريب في Backend.
- ترسل القيم المالية في JSON كنصوص.

```json
{
  "amount": "2.5000",
  "currency": "USD",
  "exchange_rate": "15000.0000",
  "final_amount_syp": "37500.00"
}
```

---

## 9. الأوزان والوحدات

- تخزن الأوزان داخليًا بالغرام.
- تخزن الأحجام وفق وحدة أساسية معرفة بوضوح.
- تستخدم Decimal أو Integer حسب الوحدة، ولا تستخدم Float.
- يفرق النظام بين الوزن المطلوب والوزن الفعلي.
- لا يحسب Frontend السعر النهائي الموثوق للوزن.

مثال:

```python
requested_weight_grams = models.PositiveIntegerField()
actual_weight_grams = models.PositiveIntegerField(null=True)
unit_price_per_kg_syp = models.DecimalField(
    max_digits=18,
    decimal_places=2,
)
```

يحسب السعر في Service مركزية واحدة ويختبر التقريب عند التحويل بين الغرام والكيلوغرام.

---

## 10. المخزون والحجز

### 10.1 الخدمات الوحيدة المسموح لها بالتعديل

```text
reserve_stock()
release_reservation()
commit_reservation()
receive_stock()
adjust_stock()
return_stock()
record_damaged_stock()
```

لا يسمح لأي View أو Serializer أو Signal أو React Component بتعديل `on_hand` أو `reserved` مباشرة.

### 10.2 الحجز المتزامن

```python
from decimal import Decimal

from django.db import transaction


@transaction.atomic
def reserve_stock(
    *,
    organization,
    variant_id,
    quantity: Decimal,
    order,
):
    balance = (
        InventoryBalance.objects
        .select_for_update()
        .get(
            organization=organization,
            variant_id=variant_id,
        )
    )

    available = balance.on_hand - balance.reserved

    if available < quantity:
        raise InsufficientStockError(
            variant_id=variant_id,
            available=available,
        )

    balance.reserved += quantity
    balance.save(update_fields=["reserved", "updated_at"])

    StockReservation.objects.create(
        organization=organization,
        order=order,
        variant_id=variant_id,
        quantity=quantity,
    )
```

### 10.3 القواعد

- تستخدم `transaction.atomic()`.
- تستخدم `select_for_update()` عند تعديل الرصيد.
- تقفل السجلات بترتيب ثابت عند تعديل عدة منتجات لتقليل Deadlocks.
- تكون المعاملة قصيرة ولا تستدعي خدمات شبكة خارجية داخل القفل.
- ترسل الإشعارات بعد Commit.
- ينشأ Stock Movement لكل تغيير فعلي.
- يمنع المخزون السالب بواسطة Service وDatabase Constraint حيث يمكن.

### 10.4 عدم استخدام Signals للمنطق الحرج

لا تستخدم Django Signals لتنفيذ قواعد أساسية مثل خصم المخزون أو إنشاء الفاتورة؛ لأنها تخفي تدفق العملية وتصعب التحكم بالترتيب والمعاملات. يمكن استخدامها فقط لأحداث ثانوية غير حرجة وبعد توثيق السبب.

---

## 11. الطلبات كآلة حالات

لا تعدل حالة الطلب بحرية. تستخدم انتقالات محددة:

```text
NEW → ACCEPTED → PICKING → READY → OUT_FOR_DELIVERY → DELIVERED
```

والانتقالات النهائية الأخرى:

```text
NEW/ACCEPTED → REJECTED أو CANCELLED
OUT_FOR_DELIVERY → DELIVERY_FAILED
DELIVERED → PARTIALLY_RETURNED أو RETURNED
```

لكل انتقال:

- صلاحية مطلوبة.
- حالات مصدر مسموحة.
- Side Effects معروفة.
- تاريخ وموظف.
- سجل حالة.
- اختبارات.

مثال:

```python
@transaction.atomic
def accept_order(*, order_id, organization, actor):
    order = (
        Order.objects
        .select_for_update()
        .get(id=order_id, organization=organization)
    )

    if order.status != OrderStatus.NEW:
        raise InvalidOrderTransitionError()

    ensure_permission(actor, "orders.accept_order")

    order.status = OrderStatus.ACCEPTED
    order.accepted_by = actor
    order.accepted_at = timezone.now()
    order.save()

    OrderStatusHistory.objects.create(
        organization=organization,
        order=order,
        status=order.status,
        changed_by=actor,
    )
```

---

## 12. Idempotency والعمليات المتكررة

يجب استخدام Idempotency في:

- إنشاء الطلب.
- بيع الكاشير.
- استلام المشتريات.
- المرتجعات.
- إغلاق الورديات.
- التسويات.

القواعد:

- يرسل العميل `Idempotency-Key` فريدًا.
- يخزن الخادم المفتاح ضمن المؤسسة والمستخدم أو الجهاز.
- تكرار المفتاح والمدخل نفسه يعيد النتيجة السابقة.
- تكرار المفتاح بمدخل مختلف يعيد خطأ Conflict.
- يحدد النظام مدة احتفاظ مناسبة بالمفاتيح.

---

## 13. الأحداث والمهام غير المتزامنة

بعد تثبيت العملية، يمكن إنتاج أحداث مثل:

```text
OrderCreated
OrderAccepted
OrderReady
StockBecameLow
ProductBecameOutOfStock
PurchaseReceived
POSSaleCompleted
ReturnCompleted
```

تستخدم الأحداث من أجل:

- Push Notifications.
- تحديث مؤشرات أو Cache.
- مهام التقارير.
- التكاملات المستقبلية.

لا تعتمد سلامة الطلب أو المخزون على نجاح المستهلك الخارجي للحدث.

### 13.1 قواعد Caching

- تستخدم Redis بنمط Cache-aside، ولا تصبح Cache مصدر الحقيقة.
- يبدأ كل مفتاح بالبيئة ومعرف المؤسسة وإصدار بنية المفتاح، مثل `royalmarket:prod:{organization_id}:v1:categories`.
- لكل مفتاح TTL محدد وسبب موثق لاختياره.
- لكل عملية كتابة مؤثرة قائمة واضحة بالمفاتيح التي يجب إبطالها أو تحديثها بعد نجاح Transaction.
- لا تخزن Permissions أو أسعار أو مخزون لمدة طويلة؛ وإذا خزنت مؤقتًا فيجب أن تكون قصيرة العمر وقابلة للإبطال فورًا.
- لا تفشل عملية الطلب أو البيع لمجرد تعطل Redis؛ تعود القراءة إلى PostgreSQL عندما يكون ذلك آمنًا.
- تمنع Cache stampede للبيانات المكلفة باستخدام قفل قصير أو Request coalescing عند الحاجة.
- تقاس Cache hits وmisses ومدة الاستجابة قبل اعتماد أن Cache مفيدة.

### 13.2 معالجة الصور

- لا تنفذ معالجة الصور الثقيلة داخل Request العادي؛ ترسل إلى Celery.
- تحفظ الصورة الأصلية عند الحاجة، وتنتج نسخ WebP محسنة بأحجام معروفة.
- تكون مهمة المعالجة Idempotent وآمنة لإعادة المحاولة.
- يسجل لكل نسخة العرض والارتفاع والحجم والصيغة ومفتاح التخزين.
- لا تقدم الواجهة الصورة الأصلية إذا كانت نسخة مناسبة لحجم العرض متاحة.

---

## 14. معايير REST API

### 14.1 الإصدار والمسارات

- تبدأ المسارات بـ `/api/v1/`.
- تستخدم أسماء جمع واضحة.
- تعتمد الأفعال على HTTP Methods عند ملاءمتها.
- تستخدم Action Endpoint للعمليات التجارية الواضحة.

أمثلة:

```text
GET  /api/v1/products/
POST /api/v1/orders/
POST /api/v1/orders/{id}/accept/
POST /api/v1/orders/{id}/complete-picking/
POST /api/v1/pos/sales/
POST /api/v1/returns/
```

### 14.2 التواريخ والقيم

- التواريخ ISO 8601 وUTC.
- القيم المالية Decimal Strings.
- المعرفات UUID Strings.
- حالات Enums موثقة.
- لا تعتمد الواجهة على نص الحالة المترجم كقيمة منطقية.

### 14.3 Pagination

مثال:

```json
{
  "results": [],
  "next": null,
  "previous": null,
  "count": 0
}
```

- كل Endpoint يعيد مجموعة قابلة للنمو يستخدم Pagination، ولا توجد استجابة غير محدودة إلا لقائمة ثابتة صغيرة وموثقة.
- الحجم الافتراضي للصفحة 25، والحد الأقصى 100، ولا يسمح للعميل بتجاوزه.
- يطبق Filtering وPermissions وعزل المؤسسة قبل Pagination.
- يستخدم ترتيب ثابت دائمًا، ويضاف `id` كحقل حسم عند تساوي قيمة الترتيب الأساسية.
- تستخدم Page-number Pagination للجداول الإدارية المعتادة، ويمكن استخدام Cursor Pagination للسجلات المتتابعة الكبيرة مثل Audit Log وحركات المخزون.
- توثق OpenAPI معاملات الصفحة وحجمها وشكل Metadata للاستجابة.
- تختبر الصفحة الأولى والأخيرة والقائمة الفارغة وتغير البيانات بين طلبَي صفحتين.

### 14.4 الأخطاء

صيغة موحدة:

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "الكمية المطلوبة غير متوفرة.",
    "details": {
      "variant_id": "uuid",
      "available": "2.000"
    },
    "request_id": "uuid"
  }
}
```

### 14.5 رموز HTTP

- `200` نجاح القراءة أو التعديل.
- `201` إنشاء سجل.
- `204` نجاح دون محتوى.
- `400` مدخلات غير صالحة.
- `401` غير مصادق.
- `403` لا يملك صلاحية.
- `404` السجل غير موجود ضمن نطاق المؤسسة.
- `409` تعارض حالة أو Idempotency.
- `422` قاعدة عمل غير قابلة للتنفيذ عند اعتماد هذا التفريق.
- `429` تجاوز معدل الطلبات.
- `500` خطأ داخلي غير متوقع.

### 14.6 التوثيق

- OpenAPI هو العقد الرسمي للواجهة.
- يولد TypeScript Client منه.
- يفشل CI عند وجود اختلاف غير مقصود بين Schema والكود.
- تتضمن العمليات الحساسة أمثلة وأكواد أخطاء موثقة.

---

## 15. قواعد React وTypeScript

### 15.1 TypeScript

- تفعيل `strict: true`.
- منع `any` إلا في حالة موثقة ومحدودة.
- عدم تكرار أنواع API يدويًا إذا أمكن توليدها.
- استخدام Union Types للحالات المعروفة.
- عدم استخدام Non-null Assertion لإخفاء خطأ تصميم.

### 15.2 المكونات

- المكون مسؤول عن عرض وتفاعل محددين.
- لا يحتوي المكون على قواعد تسعير أو مخزون موثوقة.
- تفصل مكونات العرض عن Data Fetching عندما يكبر التعقيد.
- تعالج حالات Loading وEmpty وError وSuccess.
- تكون النماذج قابلة للاستخدام بلوحة المفاتيح.

### 15.3 مصدر الحقيقة

الواجهة يمكن أن تعرض حسابًا تقديريًا لتحسين التجربة، لكن Backend يعيد دائمًا:

- السعر النهائي.
- الخصم النهائي.
- رسوم التوصيل.
- المخزون المتاح.
- الوزن والمبلغ النهائيين.
- الصلاحيات الفعلية.

### 15.4 الطلبات المتكررة

- يعطل زر التأكيد أثناء الإرسال.
- يستخدم Idempotency Key.
- لا يعتمد منع التكرار على تعطيل الزر وحده.
- لا يعيد إرسال Mutation تلقائيًا دون فهم أثرها.

### 15.5 الترجمة

- لا تكتب نصوص واجهة عامة مباشرة داخل المكونات.
- تستخدم Translation Keys.
- تختبر RTL وLTR.
- لا تستخدم `left` و`right` عندما تكون الخصائص المنطقية مثل `start` و`end` مناسبة.
- تعرض الأرقام والعملات والتواريخ وفق اللغة.

### 15.6 Loading وCaching والصور

- تستخدم React Query وحدها لحالة بيانات الخادم، ولا تنسخ Cache الخاصة بها إلى Zustand.
- تضبط `staleTime` حسب طبيعة المورد، وتبطل Query Keys المتأثرة بعد كل Mutation ناجح.
- لا تعرض بيانات مخزون أو سعر قديمة باعتبارها تأكيدًا نهائيًا؛ Backend يعيد التحقق عند الطلب أو البيع.
- تعرض القوائم والبطاقات وصفحات التفاصيل Skeleton يشبه أبعاد المحتوى النهائي بدل شاشة فارغة.
- يحدد حاوي التحميل `aria-busy`، وتتوفر حالة Error وRetry إذا فشلت العملية.
- تستخدم الصور `loading="lazy"` خارج الجزء المرئي، مع `width` و`height` أو `aspect-ratio` لمنع Layout Shift.
- لا تستخدم Lazy Loading لصورة LCP الرئيسية، وتستخدم `srcset` أو مصدرًا مكافئًا لاختيار حجم WebP المناسب.

---

## 16. قاعدة البيانات

### 16.1 PostgreSQL

- PostgreSQL هو قاعدة الإنتاج والاختبارات التكاملية المهمة.
- لا تعتمد اختبارات معاملات المخزون على SQLite.
- تستخدم الأنواع المناسبة وConstraints وفهارس واضحة.

### 16.2 الفهارس

تراجع الفهارس للحقول التالية:

- `organization_id`.
- الباركود وSKU.
- حالة وتاريخ الطلب.
- حالة المنتج والقسم والعلامة التجارية.
- حركات المخزون وتاريخها.
- رقم الفاتورة.
- رقم الهاتف.
- الموظف وتاريخ Audit Log.
- العلاقات المستخدمة بكثرة في التقارير.

لا يضاف فهرس لكل حقل دون قياس، لأن الفهارس ترفع تكلفة الكتابة.

- تنشأ الفهارس عبر Django Migrations ولا تنشأ يدويًا في الإنتاج.
- تراجع الفهارس المركبة وفق ترتيب شروط الاستعلام، وغالبًا يبدأ الفهرس بـ `organization_id` في الجداول المعزولة.
- لا يكرر فهرس موجود ضمن Unique Constraint أو فهرس آخر يغطي الاستخدام نفسه.
- تستخدم Partial Indexes للحالات النشطة أو غير المؤرشفة عندما يثبت القياس فائدتها.
- لا يفترض أن الحقل منخفض التنوع، مثل Boolean منفرد، يحتاج فهرسًا مستقلًا.
- تفحص الاستعلامات الحرجة باستخدام `EXPLAIN (ANALYZE, BUFFERS)` على بيانات بحجم واقعي.
- تراجع الفهارس البطيئة أو غير المستخدمة دوريًا، مع مراعاة أن حذفها يحتاج Migration ومراجعة أثر.

### 16.3 Constraints

تستخدم قاعدة البيانات لحماية:

- القيم غير السالبة.
- الباركود الفريد داخل المؤسسة.
- رقم الفاتورة الفريد.
- العلاقات الإلزامية.
- حالات العمل التي يمكن تمثيلها بأمان.

### 16.4 Migrations

- لا تعدل Migration سبق تشغيلها في بيئة مشتركة أو إنتاج.
- تنشأ Migration جديدة للتصحيح.
- تراجع عمليات حذف الأعمدة والجداول يدويًا.
- تنفذ Data Migrations على دفعات عند كبر البيانات.
- تفصل تغييرات Schema غير المتوافقة إلى مراحل.
- توجد خطة Rollback أو Roll-forward لكل نشر عالي الخطورة.

---

## 17. الحذف والأرشفة

### 17.1 الأرشفة

تستخدم للبيانات القابلة للتعطيل:

- المنتجات والخيارات.
- الأقسام والعلامات التجارية.
- الموظفون والعملاء.
- الموردون.
- العروض والكوبونات.

### 17.2 السجلات غير القابلة للحذف

- الفواتير.
- عناصر الفواتير.
- حركات المخزون.
- سجلات الحالات.
- Audit Logs.
- المرتجعات.
- إغلاق الورديات والتسويات.

تصحح هذه البيانات بعملية عكسية موثقة بدل الحذف أو التعديل الصامت.

---

## 18. الوقت والتواريخ

- تحفظ التواريخ في UTC.
- تعرض وفق `Asia/Damascus` في النظام الحالي.
- تستخدم Datetime واعيًا بالمنطقة الزمنية.
- لا تستخدم `datetime.now()` غير الواعي داخل كود Django.
- تحفظ أوقات انتقالات الحالات منفصلة.
- تحدد بداية ونهاية العروض بصورة غير ملتبسة.

---

## 19. الصلاحيات والتدقيق

### 19.1 Permission Checks

- توجد صلاحيات دقيقة للأفعال الحساسة.
- تستدعى صلاحيات الخادم داخل Service أو قبلها بصورة موحدة.
- الأدوار ديناميكية ومعزولة حسب المؤسسة، ويمكن إسناد أكثر من دور للموظف.
- يعتمد الأمان على أكواد الصلاحيات فقط، ولا يعتمد على اسم الدور أو رقمه.
- يمنع استخدام شروط برمجية مثل `role == "manager"` أو `role == "cashier"` في Backend أو Frontend.
- قوالب الأدوار الأولية بيانات قابلة للتعديل وليست ثوابت داخل الكود.
- يمنع النظام فقدان آخر موظف نشط يملك صلاحية إدارة الأدوار والموظفين.
- يمكن تعطيل الموظف دون حذف سجلاته.

### 19.2 Audit Log

يحتوي على:

- المؤسسة.
- المستخدم.
- العملية.
- نوع ومعرف السجل.
- القيمة السابقة والجديدة عند الإمكان.
- السبب.
- الوقت.
- Request ID.
- IP أو الجهاز عند الحاجة.

لا تستخدم Logs التقنية بديلًا عن Audit Log.

---

## 20. Logging والمراقبة

### 20.1 Structured Logging

يحتوي السجل التقني عند ملاءمته على:

```json
{
  "level": "ERROR",
  "event": "order_creation_failed",
  "request_id": "uuid",
  "organization_id": "uuid",
  "user_id": "uuid",
  "order_id": "uuid",
  "error_code": "INSUFFICIENT_STOCK"
}
```

### 20.2 ممنوع داخل Logs

- كلمات المرور.
- Session Cookies.
- Access أو Refresh Tokens.
- أسرار الخدمات.
- محتوى ملفات Excel بالكامل.
- عنوان العميل الكامل دون حاجة.
- البيانات الشخصية غير الضرورية للتشخيص.

### 20.3 Exceptions

- لا تستخدم `except Exception: pass`.
- لا تبتلع الخطأ دون تسجيل أو معالجة.
- تعرف Exceptions خاصة بالمجال.
- تحول Domain Exceptions إلى API Error Codes موحدة.

---

## 21. استيراد Excel

- لا تعدل البيانات أثناء مرحلة المعاينة.
- تستخدم عملية Import لها معرف وحالة.
- تحفظ الأخطاء لكل صف.
- يمنع التكرار حسب الباركود وSKU.
- تنفذ العمليات الكبيرة في الخلفية.
- كل تعديل مخزون ينتج Stock Movement.
- تكون العملية Idempotent أو تمنع إعادة التنفيذ غير المقصود.
- يسجل اسم الموظف والملف والوقت والنتيجة.
- لا تستخدم بيانات الملف قبل التحقق منها.

---

## 22. الطباعة والأجهزة

- لا تعتبر الطباعة جزءًا من Transaction المالية.
- تسجل الفاتورة أولًا ثم تطبع.
- فشل الطباعة يسمح بإعادة المحاولة.
- إعادة الطباعة لا تكرر البيع.
- يفصل Adapter الطابعة عن منطق البيع.
- لا ينتشر كود خاص بموديل طابعة داخل مكونات الواجهة.
- يختبر النص العربي والقص وعرض 80mm على الجهاز الحقيقي.

واجهة مقترحة:

```typescript
interface ReceiptPrinter {
  printReceipt(receipt: ReceiptDocument): Promise<PrintResult>;
  openCashDrawer?(): Promise<void>;
  getStatus?(): Promise<PrinterStatus>;
}
```

---

## 23. الاختبارات

### 23.1 Unit Tests

تغطي على الأقل:

- تحويل الدولار إلى الليرة.
- التقريب.
- متوسط تكلفة الشراء.
- حساب سعر الوزن.
- العروض والكوبونات.
- رسوم التوصيل.
- انتقالات حالة الطلب.
- صلاحيات الأدوار.

### 23.2 Integration Tests

- إنشاء طلب وحجز المخزون.
- طلبان يحاولان حجز آخر قطعة.
- تحرير الحجز عند الإلغاء.
- حذف عنصر أثناء التجهيز.
- تسجيل الوزن الفعلي.
- استلام فاتورة شراء وتحديث التكلفة.
- بيع الكاشير.
- المرتجع وتأثيره على المخزون.
- فتح وإغلاق الوردية.
- Idempotency.
- Transactional Outbox.
- عزل بيانات مؤسستين.

### 23.3 API Contract Tests

- تطابق OpenAPI مع الاستجابة الفعلية.
- ثبات Error Codes.
- إرسال Decimal كنص.
- صلاحيات كل Endpoint.
- Pagination وFiltering.

### 23.4 End-to-End Tests

- الزبون يسجل ويطلب ويستلم الطلب.
- الموظف يجهز منتجًا موزونًا.
- حذف منتج غير متوفر وإعادة حساب الفاتورة.
- الكاشير يمسح باركودًا ويبيع ويطبع.
- تنفيذ مرتجع كامل وجزئي.
- استيراد Excel مع صفوف صحيحة وخاطئة.

### 23.5 اختبارات الأجهزة

- قارئ الباركود الحقيقي.
- الطابعة الحقيقية.
- النص العربي.
- القص التلقائي.
- إعادة الطباعة بعد فشل الاتصال.

### 23.6 التغطية

- الوحدات الحرجة: هدف 90% أو أعلى.
- المشروع عمومًا: هدف 75% أو أعلى.
- لا تستخدم النسبة بديلًا عن جودة سيناريوهات الاختبار.

---

## 24. أدوات الجودة

### 24.1 Backend

يستخدم المشروع أدوات موحدة من أجل:

- Formatting.
- Linting.
- Type Checking.
- Tests.
- Coverage.
- Dependency Security Scanning.
- Migration Checking.

تثبت الإصدارات داخل ملفات المشروع ولا تعتمد على إصدار غير محدد.

### 24.2 Frontend

- Formatter موحد.
- ESLint أو ما يعادله.
- TypeScript Strict Check.
- Unit Tests.
- Component Tests عند الحاجة.
- E2E Tests للمسارات الأساسية.
- فحص Accessibility للواجهات المهمة.

---

## 25. CI/CD

يمر كل Pull Request بالمراحل التالية:

```text
Install Locked Dependencies
        ↓
Format Check
        ↓
Lint
        ↓
Type Check
        ↓
Unit Tests
        ↓
Integration Tests
        ↓
Migration Check
        ↓
OpenAPI Drift Check
        ↓
Security / Dependency Scan
        ↓
Production Build
```

قواعد النشر:

- لا ينشر كود يفشل في أي مرحلة إلزامية.
- النشر إلى Staging يسبق Production.
- تستخدم إعدادات Production الفعلية في `check --deploy` دون كشف الأسرار.
- تسجل نسخة التطبيق المنشورة.
- تؤخذ نسخة احتياطية قبل Migrations عالية الخطورة.
- يوجد Rollback أو Roll-forward موثق.

---

## 26. Git ومراجعة الكود

### 26.1 Commits

- كل Commit يركز على تغيير منطقي واحد قدر الإمكان.
- الرسالة تصف السبب والنتيجة.
- لا تخلط إعادة تنسيق شاملة مع تغيير وظيفي حساس.
- لا ترفع ملفات مولدة كبيرة دون حاجة.

### 26.2 Pull Request

يحتوي على:

- وصف المشكلة.
- الحل المختار.
- أثر قاعدة البيانات.
- أثر API.
- الاختبارات المضافة.
- لقطات للواجهة عند الحاجة.
- مخاطر النشر أو الترحيل.

### 26.3 مراجعة خاصة

أي تعديل في المجالات التالية يحتاج مراجعة دقيقة:

- المخزون.
- التسعير والعملات.
- الفواتير والمرتجعات.
- الصلاحيات.
- عزل المؤسسات.
- الورديات والصندوق.
- Migrations المدمرة.

---

## 27. الممارسات الممنوعة

- استخدام Float للأموال أو الأوزان التجارية.
- تعديل المخزون مباشرة من View أو Serializer.
- الوثوق بسعر أو خصم قادم من Frontend.
- تنفيذ منطق حرج داخل Django Signal دون توثيق ومبرر.
- استعلام سجل Tenant بالمعرف فقط دون المؤسسة.
- حذف فاتورة أو حركة مخزون أو Audit Log.
- استخدام `except Exception: pass`.
- حفظ Secret داخل الكود أو Git.
- تشغيل `DEBUG=True` في الإنتاج.
- إنشاء API غير موثق.
- دمج كود مع اختبارات فاشلة.
- تعديل Migration مطبقة في الإنتاج.
- ربط منطق البيع مباشرة بموديل طابعة واحد.
- إرسال إشعار خارجي قبل Commit المعاملة.
- إنشاء Microservice لمجرد التنظيم النظري.

---

## 28. Definition of Done

لا تعتبر المهمة البرمجية مكتملة إلا إذا:

- [ ] تطابق المتطلبات الوظيفية.
- [ ] تحترم المتطلبات غير الوظيفية ذات الصلة.
- [ ] توجد صلاحيات صحيحة على مستوى Backend.
- [ ] يعزل الاستعلام بيانات المؤسسة.
- [ ] تضاف Constraints وفهارس عند الحاجة.
- [ ] تضاف Unit وIntegration Tests المناسبة.
- [ ] ينجح Format وLint وType Check.
- [ ] ينجح CI.
- [ ] يحدث OpenAPI عند تغيير API.
- [ ] يحدث TypeScript Client عند الحاجة.
- [ ] تضاف Migration وتراجع.
- [ ] تترجم النصوص العربية والإنجليزية.
- [ ] تختبر RTL وLTR عند تغيير الواجهة.
- [ ] لا تسجل أسرار أو بيانات حساسة.
- [ ] يحدث التوثيق عند تغيير قاعدة عمل.
- [ ] توثق مخاطر النشر عند وجودها.

---

## 29. قائمة مراجعة العمليات الحرجة

### 29.1 الطلب والمخزون

- [ ] Transaction مستخدمة.
- [ ] السجلات مقفلة عند الحاجة.
- [ ] ترتيب الأقفال ثابت.
- [ ] لا يوجد استدعاء شبكة داخل القفل.
- [ ] الحجز يحرر عند الفشل أو الإلغاء.
- [ ] Stock Movement منشأة.
- [ ] العملية Idempotent.
- [ ] اختبار التزامن موجود.

### 29.2 المال والتسعير

- [ ] Decimal مستخدم.
- [ ] Snapshot محفوظ.
- [ ] سعر الصرف مثبت.
- [ ] التقريب مركزي.
- [ ] Frontend ليس مصدر الحقيقة.
- [ ] الفاتورة القديمة لا تتغير.

### 29.3 SaaS والصلاحيات

- [ ] `organization_id` موجود.
- [ ] الاستعلام مقيد بالمؤسسة.
- [ ] الصلاحية مفحوصة في الخادم.
- [ ] Cache وTask مرتبطان بالمؤسسة.
- [ ] اختبار Cross-Tenant موجود.
- [ ] العملية الحساسة مسجلة في Audit Log.

---

## 30. سجل التغييرات

| الإصدار | التاريخ | الوصف |
|---|---|---|
| 1.2 | 2026-11-26 | اعتماد Seeder idempotent وغير مدمر لكل وحدة جديدة تحتاج بيانات مرجعية أو تجريبية. |
| 1.1 | 2026-11-23 | اعتماد قواعد تفصيلية للفهارس وPagination وCaching ومعالجة الصور وLazy Loading وSkeleton Loading. |
| 1.0 | 2026-11-20 | إنشاء معايير المعمارية والكود لـDjango وReact والمخزون والعملات وSaaS والاختبارات والنشر. |

---

## 31. سياسة Seeders

- كل وحدة جديدة تحتاج بيانات مرجعية أو بيانات لتجربة الواجهة يجب أن تضيف Seeder ضمن التغيير نفسه.
- يجب أن يكون Seeder قابلًا لإعادة التشغيل دون تكرار البيانات، ومعزولًا حسب المؤسسة عند الحاجة.
- Seeder غير مدمر افتراضيًا: لا يحذف البيانات ولا يستبدل تعديلات الموظفين.
- يجب أن يملك اختبارًا يشغله مرتين ويتحقق من ثبات النتيجة.
- توثق أوامر التشغيل وخيارات تحديد المؤسسة في `docs/SEEDING.md`.

