# التقنيات المعتمدة للـ Backend

## 1. هدف الوثيقة

تحدد هذه الوثيقة التقنيات المعتمدة لبناء الـ Backend الخاص بنظام السوبر ماركت، ودور كل تقنية، وطريقة تشغيل النظام بواسطة Docker. يجب الرجوع إلى هذه الوثيقة عند تهيئة المشروع أو إضافة خدمة جديدة لتجنب إدخال تقنيات متعارضة دون حاجة واضحة.

يعتمد النظام في نسخته الأولى على بنية **Modular Monolith**: تطبيق Django واحد مقسم إلى وحدات أعمال مستقلة، وقاعدة بيانات PostgreSQL واحدة، مع قابلية التحول مستقبلًا إلى منتج SaaS متعدد المؤسسات والفروع.

## 2. ملخص الـ Stack

| المجال | التقنية المعتمدة | الاستخدام |
|---|---|---|
| لغة البرمجة | Python 3.13 | تطوير منطق النظام والـ API والمهام الخلفية |
| إطار العمل | Django 5.2 LTS | نماذج البيانات، قواعد العمل، الإدارة والمصادقة |
| REST API | Django REST Framework | بناء واجهات API لجميع تطبيقات React |
| قاعدة البيانات | PostgreSQL 18 | المصدر الدائم والوحيد لبيانات النظام |
| الاتصال بقاعدة البيانات | psycopg 3 | PostgreSQL driver |
| التخزين المؤقت والرسائل | Redis | Cache وCelery وWebSocket وRate Limiting |
| المهام الخلفية | Celery | تنفيذ العمليات الثقيلة وغير المتزامنة |
| المهام المجدولة | Celery Beat | التنبيهات والفحوصات والتقارير الدورية |
| التحديث الفوري | Django Channels | WebSocket للطلبات والتنبيهات الفورية |
| ASGI Server | Uvicorn | تشغيل Django وWebSocket في الإنتاج |
| Reverse Proxy | Nginx | HTTPS، توجيه الطلبات وتقديم ملفات الواجهات |
| توثيق API | drf-spectacular | OpenAPI وSwagger وReDoc |
| تخزين الملفات | S3-compatible storage | صور المنتجات، الفواتير وملفات الاستيراد |
| معالجة الصور | Pillow | التحقق من الصور وضغطها وإنشاء أحجام متعددة |
| إشعارات Push | Firebase Admin SDK | إرسال الإشعارات إلى تطبيق الزبون |
| Excel | openpyxl | استيراد وتصدير المنتجات والتقارير |
| PDF | WeasyPrint | الفواتير والتقارير الداعمة للعربية وRTL |
| الحاويات | Docker وDocker Compose | توحيد بيئة التطوير والتشغيل والإنتاج |

## 3. القرارات المعمارية

### 3.1 Modular Monolith

لن يبدأ النظام كـ Microservices. يتم تقسيم Django إلى تطبيقات مستقلة منطقيًا داخل مشروع واحد، مثل المنتجات والمخزون والطلبات والكاشير. يمنحنا ذلك:

- معاملات Database Transactions موثوقة بين الطلبات والمخزون والكاشير.
- سهولة التطوير والاختبار والنشر لمهندس واحد.
- تقليل تكاليف التشغيل والمراقبة.
- إمكانية فصل وحدة إلى خدمة مستقلة مستقبلًا عند وجود حاجة حقيقية.

### 3.2 REST بدل GraphQL

تعتمد تطبيقات الزبون والإدارة والكاشير والسائق على REST API بإصدار واضح:

```text
/api/v1/
```

تستخدم WebSocket فقط للأحداث التي تحتاج تحديثًا فوريًا، ولا تستخدم بديلًا عن REST في العمليات العادية.

### 3.3 Shared Database وShared Schema

لدعم التحول مستقبلًا إلى SaaS، تستخدم المؤسسات قاعدة بيانات وSchema مشتركة، وتحتوي البيانات التجارية على مفاتيح العزل المناسبة:

```text
organization_id
branch_id
warehouse_id
```

يوجد في النسخة الأولى سجل واحد للفرع والمستودع، لكن التصميم لا يفترض أنهما سيبقيان وحيدين.

يجب أن تكون القيود الفريدة، الاستعلامات، Cache keys، مهام Celery ومسارات الملفات واعية بالمؤسسة `organization` لمنع تسرب البيانات بين العملاء مستقبلًا.

### 3.4 البنية المؤسسية الأساسية

تعرّف البنية منذ البداية داخل تطبيق `organizations`:

```text
Organization
└── Branch
    └── Warehouse
```

- تستخدم الكيانات UUID مع `created_at` و`updated_at`.
- تحفظ الأسماء بالعربية والإنجليزية، وتستخدم المؤسسة `slug` موحدًا بحروف صغيرة.
- يكون كود الفرع والمستودع موحدًا بحروف كبيرة وفريدًا داخل المؤسسة.
- يسمح بفرع افتراضي واحد لكل مؤسسة ومستودع افتراضي واحد لكل فرع عبر Partial Unique Constraints.
- يحمل المستودع `organization_id` و`branch_id`، وتتحقق Service من أن الفرع يتبع المؤسسة نفسها.
- تستخدم علاقات `PROTECT` لمنع حذف مؤسسة أو فرع يحتوي بيانات تابعة؛ تستخدم الأرشفة بواسطة `is_active` بدل الحذف التشغيلي.
- تنشئ خدمة ذرية واحدة المؤسسة والفرع والمستودع الافتراضيين، وتتراجع المعاملة كاملة إذا فشل أي جزء.

## 4. Django والتطبيقات الداخلية

يقترح تنظيم المشروع على الشكل التالي:

```text
backend/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   ├── testing.py
│   │   └── production.py
│   ├── urls.py
│   ├── asgi.py
│   ├── celery.py
│   └── routing.py
├── apps/
│   ├── accounts/
│   ├── organizations/
│   ├── branches/
│   ├── catalog/
│   ├── inventory/
│   ├── purchasing/
│   ├── orders/
│   ├── delivery/
│   ├── promotions/
│   ├── pos/
│   ├── payments/
│   ├── notifications/
│   ├── reports/
│   ├── audit/
│   └── common/
├── tests/
├── manage.py
├── pyproject.toml
└── Dockerfile
```

داخل كل تطبيق أعمال:

```text
catalog/
├── models/
├── api/
│   ├── serializers.py
│   ├── views.py
│   ├── filters.py
│   └── urls.py
├── services/
├── selectors/
├── permissions.py
├── tasks.py
└── tests/
```

- `services`: عمليات الكتابة وقواعد العمل والمعاملات.
- `selectors`: استعلامات القراءة المعقدة والمحسنة.
- `api`: طبقة HTTP فقط، ولا يوضع فيها منطق أعمال ثقيل.
- `tasks`: مهام Celery.
- `permissions`: صلاحيات الوحدة.

## 5. حزم Python الأساسية

الحزم المبدئية المقترحة في `pyproject.toml`:

```text
Django
djangorestframework
psycopg[binary]
django-filter
drf-spectacular
django-cors-headers
django-environ
django-redis
channels
channels-redis
uvicorn
celery
django-storages
boto3
Pillow
firebase-admin
openpyxl
WeasyPrint
```

يتم تثبيت أحدث Patch متوافق داخل السلاسل المعتمدة، مع تثبيت الإصدارات في Lock file. لا تضاف مكتبة جديدة إذا أمكن تنفيذ المتطلب بوضوح باستخدام Django أو المكتبات المعتمدة.

## 6. قاعدة البيانات والأموال والمخزون

### 6.1 PostgreSQL

PostgreSQL هو مصدر الحقيقة لجميع البيانات. تستخدم خصائصه التالية:

- Transactions للطلبات والبيع والمرتجعات.
- Row-level locking عند حجز أو خصم المخزون.
- Check Constraints لمنع القيم غير الصالحة.
- Unique Constraints المقيدة بالمؤسسة.
- Indexes للباركود وحالة الطلب والمخزون والبحث.
- امتداد `pg_trgm` للبحث التقريبي عن أسماء المنتجات والعلامات التجارية.
- فهارس مركبة تبدأ غالبًا بـ `organization_id` وتطابق أنماط الفلترة والترتيب الفعلية.
- Partial Indexes للحالات النشطة أو غير المؤرشفة عندما تثبت خطط الاستعلام فائدتها.
- مراجعة الاستعلامات الحرجة باستخدام `EXPLAIN ANALYZE` قبل وبعد إضافة الفهرس.

لا يستخدم MongoDB أو Firebase Database لتخزين بيانات الأعمال.

### 6.2 الأموال والعملات

يمنع استخدام `float` للأموال أو الأوزان. تستخدم حقول `NUMERIC` في PostgreSQL و`Decimal` في Python.

عند البيع أو إنشاء الطلب، تحفظ القيم التاريخية التالية ولا يعاد حسابها لاحقًا:

```text
unit_price
currency: USD | SYP
exchange_rate
unit_price_syp
quantity_or_weight
line_total_syp
```

تكلفة الشراء تسجل بالدولار، وسعر البيع يمكن أن يكون بالدولار أو الليرة، بينما المبلغ النهائي المحصل يسجل بالليرة السورية.

### 6.3 المخزون

لا تعدل كمية المخزون مباشرة دون تسجيل حركة. يجب أن تشمل كل حركة:

```text
variant_id
warehouse_id
movement_type
quantity
reason
reference_type
reference_id
performed_by
created_at
```

تدار الكمية المتاحة والمحجوزة ضمن معاملات ذرية لمنع البيع الزائد عند وصول طلبين متزامنين.

## 7. Redis وCelery

### 7.1 Redis

يستخدم Redis في:

- Celery message broker.
- Cache للبيانات المناسبة.
- Django Channels channel layer.
- Rate limiting.
- أقفال قصيرة العمر ومنع تنفيذ العمليات المكررة.

Redis ليس مصدرًا دائمًا للطلبات أو المخزون.

تستخدم Cache بنمط Cache-aside، وتحتوي مفاتيحها على البيئة ومعرف المؤسسة وإصدار المفتاح. لكل قيمة TTL وآلية إبطال مرتبطة بعمليات الكتابة. لا يسمح بأن يؤدي فشل Redis إلى فشل الطلب أو البيع إذا كانت PostgreSQL متاحة، ولا تستخدم Cache طويلة العمر للمخزون أو الأسعار أو الصلاحيات المتغيرة.

### 7.2 Celery

تنفذ Celery العمليات التالية خارج دورة HTTP:

- استيراد وتصدير Excel.
- معالجة صور المنتجات.
- توليد PDF والتقارير الكبيرة.
- إرسال Push Notifications.
- تحديثات المنتجات الجماعية.
- عمليات التنبيه وإعادة المحاولة.

تستخدم Celery Beat للمهام المجدولة:

- فحص المخزون المنخفض.
- فحص تواريخ الصلاحية.
- إنشاء التقارير الدورية.
- تنظيف البيانات المؤقتة.
- إعادة محاولة الإشعارات الفاشلة.

يجب أن تكون مهام Celery قابلة لإعادة التنفيذ بأمان `idempotent` قدر الإمكان.

## 8. Realtime وWebSocket

تستخدم Django Channels وRedis لإرسال الأحداث الفورية:

- وصول طلب جديد إلى لوحة الإدارة.
- تغير حالة الطلب أو التجهيز.
- تعيين الطلب للسائق.
- تغير حالة التوصيل.
- تنبيهات تشغيلية داخل لوحة الإدارة.

تستخدم الواجهات WebSocket القياسي أو عميلًا يدعم إعادة الاتصال. لا يستخدم `socket.io-client` لأن Socket.IO بروتوكول إضافي غير متوافق مباشرة مع Django Channels.

## 9. المصادقة والصلاحيات

### 9.1 المستخدمون

ينشأ `Custom User Model` منذ أول Migration، ويكون رقم الهاتف معرفًا أساسيًا لحساب الزبون. يدمج مزود OTP الخاص بالمشروع خلف Service Interface حتى يمكن تغييره دون تعديل منطق الحسابات.

يفصل النظام الهوية العامة عن علاقتها بكل مؤسسة:

- `User` هوية عامة برقم هاتف واحد، ويمكنها الارتباط بأكثر من مؤسسة مستقبلًا.
- `CustomerProfile` يربط المستخدم كعميل بمؤسسة، ويكون فريدًا داخل `(organization, user)`.
- `EmployeeProfile` يربط المستخدم كموظف بمؤسسة، مع فرع اختياري وكود موظف فريد داخل المؤسسة.
- المسمى الوظيفي وصفي فقط ولا يمنح أي صلاحية؛ الصلاحيات تأتي لاحقًا من الأدوار الديناميكية.
- تستخدم علاقات `PROTECT` لحماية تاريخ الطلبات والتدقيق من حذف المستخدم أو المؤسسة أو الفرع بالخطأ.
- يتحقق الخادم من أن فرع الموظف يتبع المؤسسة نفسها، وتغطي اختبارات Cross-Tenant هذا الشرط.

تعتمد دورة OTP القواعد التالية:

- يعزل مزود الرسائل خلف `SmsGateway`، بينما يدير `OtpService` التوليد والتحقق والحدود.
- يرسل المزود طلب `POST` يحتوي `message` و`to`، ويمرر مفتاح الخدمة في ترويسة `Authorization`.
- يستخدم `stub` في التطوير والاختبارات، ويمنع تشغيله ضمن إعدادات الإنتاج.
- يولد الرمز الحقيقي باستخدام مولد عشوائي آمن، ويحفظ HMAC فقط داخل تحدي Redis قصير العمر.
- يرتبط التحدي بمعرف UUID ورقم الهاتف واللغة، ولا ينشأ المستخدم الجديد قبل نجاح التحقق.
- تحدد مدة الانتهاء وإعادة الإرسال وعدد المحاولات وحدود الهاتف وIP من متغيرات البيئة.
- لا تسجل مفاتيح الخدمة أو الرمز أو رقم الهاتف كاملًا، ولا يعاد الرمز في استجابة API.
- يستخدم تطبيق الويب Session Cookie مع CSRF عبر المسارات:

```text
GET  /api/v1/auth/csrf/
POST /api/v1/auth/otp/request/
POST /api/v1/auth/otp/verify/
GET  /api/v1/auth/me/
POST /api/v1/auth/logout/
```

### 9.2 آليات المصادقة

- تطبيقات المتصفح: Cookies آمنة من نوع `HttpOnly`, `Secure`, `SameSite` مع حماية CSRF.
- تطبيق الكاشير Desktop أو التطبيقات الأصلية مستقبلًا: Access Token قصير العمر وRefresh Token قابل للتدوير عند الحاجة.
- لا تحفظ Refresh Tokens في `localStorage` ولا يعتمد على `crypto-js` كحاجز أمني.

يمكن إضافة `djangorestframework-simplejwt` عندما يحتاج تطبيق Desktop إلى JWT، ولا يلزم استخدام JWT لكل تطبيقات المتصفح.

### 9.3 الصلاحيات

يعتمد النظام RBAC مخصصًا ومعزولًا حسب المؤسسة، باستخدام كيانات `Role` و`Permission` و`RolePermission` و`EmployeeRole`. الأدوار ديناميكية ينشئها المستخدم المخول، ولا توجد أسماء أدوار ثابتة داخل الكود.

أما كتالوج الصلاحيات فيبقى معرفًا بواسطة النظام؛ لأن كل كود صلاحية يقابل عملية Backend حقيقية، مثل:

```text
products.create
products.change_price
inventory.adjust
orders.accept
orders.cancel
orders.refund
pos.open_shift
pos.close_shift
reports.view_profit
roles.manage
employees.assign_roles
```

يمكن إسناد دور واحد أو عدة أدوار للموظف، وتحسب صلاحياته الفعلية من اتحاد صلاحيات أدواره النشطة داخل المؤسسة الحالية. يجوز إنشاء قوالب أولية للأدوار، لكنها سجلات قابلة لإعادة التسمية والتعديل وليست ثوابت برمجية.

يجب التحقق من كود الصلاحية في الـ Backend دائمًا، حتى لو أخفت واجهة React الزر عن الموظف. يمنع استخدام شروط تعتمد على اسم الدور مثل `role == "manager"`. كما يجب منع إزالة صلاحية إدارة الأدوار من آخر موظف نشط قادر على إدارتها.

### 9.4 سجل النشاط

ينشأ Audit Log مخصص للعمليات الحساسة، ويسجل على الأقل:

```text
organization
employee
action
resource_type
resource_id
old_values
new_values
ip_address
request_id
created_at
```

## 10. تصميم API

تستخدم الاستجابات بنية موحدة بقدر الإمكان:

```json
{
  "data": {},
  "message": "تمت العملية بنجاح",
  "errors": null,
  "request_id": "01H..."
}
```

ويجب أن تدعم API:

- Pagination من الخادم.
- Filtering وSearching وOrdering.
- `Accept-Language` للعربية والإنجليزية.
- Rate limiting للـ OTP وتسجيل الدخول والعمليات الحساسة.
- Idempotency keys لإنشاء الطلب والدفع وعمليات الكاشير الحساسة.
- OpenAPI schema محدثة ضمن CI.
- توليد TypeScript client للواجهات من OpenAPI لتقليل عدم التطابق.

الحجم الافتراضي للصفحة 25 عنصرًا والحد الأقصى 100. تستخدم جميع القوائم القابلة للنمو ترتيبًا ثابتًا مع `id` كحقل حسم، وتطبق الصلاحيات وعزل المؤسسة والفلترة قبل Pagination. يمكن استخدام Cursor Pagination للسجلات الكبيرة المتتابعة، مثل Audit Log وحركات المخزون.

## 11. الملفات والصور والتقارير

### 11.1 Object Storage

تخزن صور المنتجات وملفات Excel وPDF في خدمة S3-compatible. يمكن استخدام MinIO داخل بيئة التطوير، وخدمة مثل Cloudflare R2 أو Amazon S3 في الإنتاج.

تتضمن مسارات الملفات `organization_id` لتجنب التداخل بين المؤسسات مستقبلًا.

### 11.2 الصور

تستخدم Pillow من أجل:

- التحقق من نوع وحجم الصورة.
- إزالة Metadata غير المطلوبة عند المعالجة.
- ضغط الصور وتحويل نسخ العرض إلى WebP افتراضيًا.
- إنشاء Thumbnail وحجم للبطاقات وحجم لصفحة التفاصيل.
- حفظ العرض والارتفاع ونسبة الأبعاد لكل نسخة.
- تنفيذ المعالجة بواسطة Celery كمهمة Idempotent قابلة لإعادة المحاولة.
- إبقاء الأصل لإعادة المعالجة حسب سياسة التخزين، وعدم تقديمه للزبون عند توفر نسخة محسنة.

### 11.3 التقارير

- `openpyxl` لاستيراد وتصدير Excel.
- `WeasyPrint` لإنشاء PDF يدعم العربية واتجاه RTL.
- الطباعة الحرارية للكاشير تتم عبر ESC/POS من جهاز الكاشير، وليست مهمة Django المباشرة.

## 12. الإشعارات

يستخدم `firebase-admin` لإرسال Push Notifications. مسار الإرسال:

```text
Django service
→ إنشاء Notification record
→ Celery task
→ Firebase Cloud Messaging
→ تحديث حالة الإرسال والـ Device Token
```

يجب تسجيل نجاح وفشل الإرسال، وتعطيل Device Tokens غير الصالحة تلقائيًا.

## 13. Docker وبيئات التشغيل

### 13.1 خدمات Docker Compose

```text
postgres
redis
backend
celery-worker
celery-beat
nginx
minio          # في التطوير فقط
```

تطبيقات React تضاف كخدمات مستقلة في التطوير، ثم تبنى كملفات ثابتة وتقدم بواسطة Nginx في الإنتاج.

### 13.2 ملفات Compose

```text
compose.yaml
compose.dev.yaml
compose.prod.yaml
```

- `compose.yaml`: التعريف المشترك للخدمات والشبكات والأقراص.
- `compose.dev.yaml`: Hot Reload، المنافذ وأدوات التطوير.
- `compose.prod.yaml`: إعدادات الإنتاج، القيود، Health checks وعدم عرض المنافذ الداخلية.

### 13.3 Backend Dockerfile

يجب أن يستخدم:

- Python slim base image.
- Multi-stage build عند الحاجة.
- مستخدمًا غير `root`.
- Lock file لتثبيت الحزم بشكل قابل للتكرار.
- Health check endpoint.
- عدم نسخ `.env` أو الأسرار إلى Image.

### 13.4 توجيه Nginx

```text
/api/       → Django REST API
/ws/        → Uvicorn/Django Channels
/admin/     → تطبيق لوحة الإدارة
/pos/       → تطبيق الكاشير Web
/driver/    → تطبيق السائق
/           → تطبيق الزبون
```

يعمل تطبيق Tauri، إن اعتمد للكاشير، مباشرة على Windows للوصول إلى قارئ الباركود والطابعة؛ لا يشغل داخل Docker.

## 14. الاختبارات والجودة

حزم التطوير والاختبار:

```text
pytest
pytest-django
factory-boy
freezegun
coverage
ruff
mypy
django-stubs
```

يجب تغطية السيناريوهات الحرجة التالية:

- إنشاء الطلب وحجز المخزون.
- تنفيذ طلبين متزامنين على مخزون محدود.
- تسجيل الوزن الحقيقي أثناء التجهيز.
- حذف العنصر غير المتوفر من الطلب.
- تحويل سعر USD إلى SYP وتثبيت سعر الصرف التاريخي.
- البيع والمرتجعات وورديات الكاشير.
- تطبيق العروض والكوبونات.
- الصلاحيات وسجل النشاط.
- منع تنفيذ الطلب أو الدفعة مرتين.
- عزل بيانات المؤسسات.

## 15. المراقبة والنسخ الاحتياطي

يستخدم في الإنتاج:

- Sentry لتسجيل الأخطاء.
- Structured logging بصيغة JSON.
- Request ID لربط سجلات الواجهة والخادم والمهام.
- Uptime monitoring لنقاط الصحة.
- نسخ احتياطي دوري لـ PostgreSQL وObject Storage.
- اختبار استعادة النسخة الاحتياطية دوريًا، وليس الاكتفاء بإنشائها.

يمكن استخدام `structlog` للسجلات المنظمة وSentry SDK لمراقبة Django وCelery.

## 16. تقنيات غير معتمدة حاليًا

لن تستخدم في النسخة الأولى:

- FastAPI أو Node.js كـ Backend ثانٍ.
- Microservices.
- GraphQL.
- MongoDB.
- Firebase Authentication أو Firebase Database.
- Kafka.
- Elasticsearch أو Meilisearch.
- Kubernetes.
- Offline synchronization للكاشير.
- PostGIS ما لم تظهر حاجة فعلية لمضلعات ومسافات جغرافية معقدة.

إضافة أي تقنية من هذه القائمة مستقبلًا تتطلب حاجة موثقة وقرارًا معماريًا جديدًا.

## 17. الخلاصة التنفيذية

الـ Backend المعتمد هو:

```text
Python 3.13
Django 5.2 LTS
Django REST Framework
PostgreSQL 18
Redis
Celery + Celery Beat
Django Channels
Uvicorn
Firebase Admin SDK
S3-compatible storage
Docker Compose
Nginx
```

توفر هذه المجموعة أساسًا مناسبًا للفرع والمستودع الواحد في النسخة الأولى، مع المحافظة على قابلية إضافة فروع ومستودعات ومؤسسات متعددة وتحويل النظام إلى SaaS لاحقًا.
