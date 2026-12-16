# دليل المراجعة التقنية لمشروع RoyalMarket

هذا الدليل يختصر مسارات المراجعة المفيدة لمهندس أو شركة تريد تقييم المشروع بسرعة. المشروع ليس مجرد واجهات عرض؛ معظم القواعد التجارية منفذة ومحمية باختبارات على مستوى الخدمات وواجهات API والمتصفح.

## 1. نقطة البداية

- وصف النظام وتشغيله: [`README.md`](../README.md)
- حالة التنفيذ الحالية: [`CURRENT_IMPLEMENTATION_STATUS.md`](CURRENT_IMPLEMENTATION_STATUS.md)
- المتطلبات الوظيفية: [`REQUIREMENTS.md`](REQUIREMENTS.md)
- المتطلبات غير الوظيفية: [`NON_FUNCTIONAL_REQUIREMENTS.md`](NON_FUNCTIONAL_REQUIREMENTS.md)
- قرارات التقنية: [`BACKEND_TECH_STACK.md`](BACKEND_TECH_STACK.md) و[`FRONTEND_TECH_STACK.md`](FRONTEND_TECH_STACK.md)

## 2. Backend وقواعد الأعمال

### العزل والاستعداد لـ SaaS

- نماذج المؤسسة والفرع والمستودع: [`backend/apps/organizations/models.py`](../backend/apps/organizations/models.py)
- إنشاء متجر مع القيم الافتراضية: [`backend/apps/organizations/services.py`](../backend/apps/organizations/services.py)
- حدود المؤسسة مطبقة في خدمات واستعلامات الوحدات، ولا يعتمد النظام على متجر ثابت داخل الكود.

### الصلاحيات الديناميكية

- النماذج والخدمات: [`backend/apps/access_control`](../backend/apps/access_control)
- الصلاحيات معرفة بأكواد مستقرة، بينما الأدوار قابلة للإنشاء والتعديل والإسناد من لوحة React.
- توجد حماية تمنع سحب آخر صلاحية إدارية فعالة، وتغطية لاختبارات API والخدمات.

### المخزون والطلبات

- حركات وحجز المخزون: [`backend/apps/inventory/services.py`](../backend/apps/inventory/services.py)
- دورة الطلب والفاتورة: [`backend/apps/orders/services.py`](../backend/apps/orders/services.py)
- تعتمد العمليات المالية والمخزنية معاملات قاعدة بيانات وقفل الصفوف وIdempotency بدل تحديثات منفصلة قابلة للتعارض.
- الوزن الحقيقي للمنتج يسجل أثناء التجهيز، ويعاد احتساب الفاتورة والحجز عند التخفيض أو حذف بند غير متوفر.

### نقاط البيع

- منطق الورديات والبيع والمرتجعات: [`backend/apps/pos/services.py`](../backend/apps/pos/services.py)
- لا يثق الخادم بالأسعار المرسلة من المتصفح، ويعيد حساب الخصم والمخزون داخل المعاملة.

### الملفات والصور

- رفع الصور والتحقق منها: [`backend/apps/catalog/image_services.py`](../backend/apps/catalog/image_services.py)
- المعالجة غير المتزامنة: [`backend/apps/catalog/tasks.py`](../backend/apps/catalog/tasks.py)
- تحفظ النسخ المحسنة بصيغة WebP وأحجام متعددة في تخزين محلي أو S3-compatible.

## 3. Frontend

المشروع Monorepo باستخدام npm workspaces:

- لوحة الإدارة: [`frontend/apps/admin`](../frontend/apps/admin)
- متجر الزبون: [`frontend/apps/customer`](../frontend/apps/customer)
- الكاشير: [`frontend/apps/pos`](../frontend/apps/pos)
- عميل API مشترك: [`frontend/packages/api-client`](../frontend/packages/api-client)
- مكونات مشتركة: [`frontend/packages/ui`](../frontend/packages/ui)

تستخدم الواجهات TypeScript وReact Query للفصل بين server state وUI state، مع مسارات محمية بالصلاحيات، ترجمة عربية/إنجليزية، RTL، حالات Skeleton، ومعالجة أخطاء موحدة.

مثال حديث متكامل هو نموذج المنتج في [`ProductFormDialog.tsx`](../frontend/apps/admin/src/features/catalog/products/ProductFormDialog.tsx): يسمح باختيار صور متعددة وترتيبها وتحديد الرئيسية قبل إنشاء المنتج، ثم ينشئ المنتج ويرفع الصور بالترتيب، ويحافظ على الملفات الفاشلة لإعادة المحاولة دون إنشاء منتج مكرر.

## 4. الاختبارات والجودة

- اختبارات Backend موزعة داخل كل وحدة تحت `backend/apps/*/tests`.
- اختبارات React بجانب المكونات والميزات.
- اختبارات متصفح حقيقية في [`frontend/e2e`](../frontend/e2e).
- إعداد CI في [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) يشغل التنسيق والـ lint والـ type-check والاختبارات والبناء.
- إعدادات Ruff وmypy وpytest موجودة في [`backend/pyproject.toml`](../backend/pyproject.toml).

اختبارات End-to-End تغطي، من بين أمور أخرى:

- دورة طلب من الزبون حتى التسليم والتحصيل.
- منع تكرار الطلب عند إعادة الإرسال.
- التنافس على آخر كمية في المخزون.
- صلاحيات الموظفين وسجل النشاط.
- العروض والكوبونات والكاشير والمرتجعات.
- WebSocket وإدارة التركيز وإضافة صور المنتج أثناء الإنشاء.

## 5. التشغيل والإنتاج

- بيئة التطوير: [`compose.yaml`](../compose.yaml) مع [`compose.dev.yaml`](../compose.dev.yaml)
- اختبارات Backend المعزولة: [`compose.test.yaml`](../compose.test.yaml)
- إعداد الإنتاج: [`compose.prod.yaml`](../compose.prod.yaml)
- دليل النشر: [`PRODUCTION_DEPLOYMENT.md`](PRODUCTION_DEPLOYMENT.md)

إعداد الإنتاج يستخدم حاويات منفصلة، مستخدم Backend غير root، health checks، تخزين وسائط دائم، Caddy للـ HTTPS، وNginx لتقديم تطبيقات React وتمرير WebSocket.

## 6. ما هو مؤجل بوضوح

- ربط طابعة ESC/POS ودرج النقد حتى تتوفر الأجهزة الحقيقية للاختبار.
- مفاتيح SMS وFirebase الإنتاجية.
- مزامنة الكاشير عند انقطاع الإنترنت.
- اختيار مزود المراقبة والنسخ الاحتياطي وفق بيئة الاستضافة.

هذه الحدود موثقة عمدًا ولا تقدم النسخة الحالية على أنها جاهزة للإنتاج قبل اختبار التكاملات الخارجية والأجهزة.
