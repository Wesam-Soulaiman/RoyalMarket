# سياسة Seeders في RoyalMarket

## القاعدة المعتمدة

كل وحدة جديدة تحتوي بيانات مرجعية أو بيانات مطلوبة لتجربة الواجهة يجب أن تتضمن Seeder في نفس التغيير البرمجي. لا تعتبر الوحدة مكتملة قبل إضافة Seeder واختباره عندما تكون بيانات البداية مفيدة لها.

يجب أن يكون كل Seeder:

- قابلًا لإعادة التشغيل دون إنشاء سجلات مكررة (Idempotent).
- معزولًا حسب `Organization` عندما تكون البيانات خاصة بمتجر.
- غير مدمر: لا يحذف البيانات ولا يستبدل تعديلات الموظفين تلقائيًا.
- قابلًا لتحديد المتجر من وسيط واضح مثل `--organization-slug`.
- محميًا باختبارات تشغله مرتين وتتحقق من عدم التكرار.
- متوافقًا مع Services وقيود قاعدة البيانات وآلية إبطال Cache الخاصة بالوحدة.

## Seeders الحالية

بعد تشغيل `bootstrap_store` يمكن إنشاء شجرة الأقسام التجريبية للمتجر الافتراضي:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_categories
```

لتحديد متجر آخر:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_categories --organization-slug=other-store
```

الأمر ينشئ أقسامًا عربية وإنجليزية متعددة المستويات. إذا وجد قسمًا يحمل `slug` نفسه، يتركه كما هو ولا يستبدل أي تعديل أدخله الموظف.

لإنشاء العلامات التجارية التجريبية:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_brands
```

## المنتجات التجريبية ومتغيراتها

ينشئ الأمر التالي مجموعة منتجات تغطي البيع بالقطعة والوزن، والعملتين `USD` و`SYP`، والمنتجات ذات الحجم الواحد والمتعددة الأحجام:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_products
```

## مخزون تجريبي قابل للتدقيق

بعد إنشاء المنتجات يمكن تهيئة رصيد تجريبي لكل خيار منتج في المستودع الفعّال:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_inventory
```

يشغّل `seed_inventory` بذور المنتجات المطلوبة أولًا، ثم ينشئ الأرصدة المفقودة ويسجل الكمية الافتتاحية كحركة مخزون فعلية. الأمر قابل لإعادة التشغيل وغير مدمر؛ أي رصيد لديه حركة سابقة أو كمية فعلية يتركه كما هو ولا يستبدل تعديلات الموظفين. ويمكن استهداف متجر آخر باستخدام `--organization-slug=other-store`.

## جلسات الجرد التجريبية

لإنشاء جلسة جرد معتمدة فيها فرق موثق وجلسة مفتوحة لإكمال العد:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_stock_counts --organization-slug=royal-market
```

يشغّل `seed_stock_counts` بذور المخزون المطلوبة أولًا، ثم ينشئ جلستين برمزين ثابتين. جلسة الجرد المعتمدة تنشئ حركة `count_adjustment` واحدة فقط، وإعادة تشغيل الأمر لا تكرر الجلسات ولا حركة المخزون. إذا كان للمستودع جلسة مفتوحة أخرى، لا يستبدلها Seeder ولا ينشئ جلسة متعارضة معها.

## الموردون وفواتير الشراء التجريبية

لإضافة موردين وفاتورتي شراء تجريبيتين، إحداهما مستلمة إلى المخزون والأخرى مسودة:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_procurement --organization-slug=royal-market
```

يشغّل `seed_procurement` بذور المخزون المطلوبة أولًا، ثم ينشئ البيانات المفقودة فقط. الفاتورة المستلمة تستخدم مفتاح استلام ثابتًا، لذلك لا تتكرر حركة `purchase_receipt` ولا تزداد الكمية مرة ثانية عند إعادة تشغيل الأمر. لا يغيّر الأمر فواتير أو موردين موجودين ولا يستبدل تعديلات الموظفين.

## العملاء والطلبات التجريبية

لإنشاء منطقة توصيل وسعر صرف وعميل بعنوان وطلب جديد محجوز المخزون، إضافة إلى طلب جاهز مع فاتورة:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_orders --organization-slug=royal-market
```

يشغّل `seed_orders` بذور المخزون أولًا، ثم ينشئ البيانات التجريبية ذات المعرفات الثابتة فقط. يحتفظ بطلب جديد لعرض الحجز، وينشئ طلبًا ثانيًا يمر بالقبول والتجهيز والجاهزية ليعرض الفاتورة وحركة `online_sale`. مفاتيح الإنشاء ثابتة، لذلك لا تتكرر الطلبات أو الحجوزات أو حركة البيع أو الفاتورة عند إعادة تشغيل الأمر.

## سائق وإسناد توصيل تجريبيان

لإنشاء موظف توصيل تجريبي بدور ديناميكي يحمل صلاحيات السائق، وإسناد طلب جاهز واحد إليه:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_delivery --organization-slug=royal-market
```

يشغّل `seed_delivery` بذور الطلبات المطلوبة أولًا، ثم ينشئ الموظف `DRIVER-001` والدور والصلاحيات المفقودة فقط. إذا كان للسائق إسناد سابق فلا ينشئ إسنادًا آخر، ولا يحذف الأدوار أو الصلاحيات المضافة يدويًا؛ لذلك يمكن إعادة تشغيله بأمان.

## إشعارات Push تجريبية آمنة

لإنشاء جهاز غير فعال وسجل إشعار تجريبي من دون إجراء أي اتصال مع Firebase:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_notifications --organization-slug=royal-market
```

يشغّل `seed_notifications` بذور الطلبات المطلوبة أولًا، ثم ينشئ FID تجريبيًا معطلًا وإشعارًا بحالة `disabled`. لا يرسل الأمر رسالة حقيقية، ولا يفعّل الجهاز، ويستخدم مفاتيح ثابتة لذلك يعيد التشغيل دون تكرار أي سجل.

## سجل نشاط تجريبي

لإنشاء حدث نظام واحد يمكن استخدامه للتحقق من البحث والفلاتر ونافذة التفاصيل في صفحة سجل النشاط:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_audit --organization-slug=royal-market
```

ينشئ `seed_audit` حدثًا واحدًا ثابتًا باسم `system.audit.demo_created` ومن دون موظف منفذ لأنه يمثل عملية نظام. يتحقق الأمر من وجود الحدث قبل إنشائه، ولا يحذف سجلًا ولا يعدله لأن سجل النشاط Append-only. يستدعيه إعداد Playwright تلقائيًا لضمان وجود سجل معروف لاختبار الواجهة.

## بيانات اختبارات End-to-End

يجهز الأمر التالي حسابات مخصصة للزبون والمدير والسائق، ويمنح الموظفين أدوارًا ديناميكية مناسبة، ويحفظ عنوان الزبون، ويشغّل Seeders الكتالوج والمخزون والطلبات المطلوبة للاختبار:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_e2e --organization-slug=royal-market --password="كلمة-مرور-اختبار-قوية"
```

هذا Seeder مخصص لبيئات التطوير والاختبار فقط، ويرفض العمل ما لم تكن `E2E_SEED_ENABLED=true`. يعيد ضبط كلمات مرور الحسابات المخصصة ذات الرموز `E2E-ADMIN` و`E2E-DRIVER` ورقم زبون الاختبار في كل تشغيل، لكنه لا يغير أي حساب فعلي ولا يحذف الطلبات. ينشئ أيضًا دورًا غير مسند باسم `E2E Access Management` لاختبار تعديل الصلاحيات وإسناد الأدوار وسحبها من واجهة React دون تغيير أدوار التشغيل. يضمن رصيدًا متاحًا للاختبارات بواسطة حركات `admin_adjustment` موثقة باسم مدير الاختبار فقط عندما ينخفض الرصيد عن الحد التجريبي، ولا يكرر التسوية عندما يكون الرصيد كافيًا. يستدعيه Playwright تلقائيًا عند تشغيل `npm run test:e2e`، وهو قابل لإعادة التشغيل دون تكرار المستخدمين أو الملفات أو الأدوار أو العنوان.

لإضافة صورة تجريبية مولدة محليًا لكل منتج دون استبدال أي صورة موجودة:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_product_images
```

ينشئ `seed_product_images` الصور المفقودة فقط، ثم يرسلها إلى عامل Celery لإنتاج نسخ WebP. يمكن تشغيله أكثر من مرة بأمان.

تعتمد واجهة الزبون العامة على `seed_products` و`seed_inventory` و`seed_product_images` معًا: لن يظهر المنتج في المتجر إلا إذا كان فعالًا، ولديه متغير فعال ورصيد متاح أكبر من المحجوز. لذلك لا يوجد Seeder منفصل للواجهة؛ فهي تقرأ بيانات الكتالوج والمخزون الحقيقية نفسها.

يشغّل `seed_products` بذور الأقسام والعلامات التجارية المطلوبة أولًا، ثم ينشئ المنتج ومتغيراته داخل `royal-market`. يمكن استهداف متجر آخر باستخدام `--organization-slug=other-store`.

ينشئ الأمر أيضًا خصائص المنتج التجريبية لسائل جلي نورا: الرائحة بقيمتي ليمون وتفاح، واللون بقيمتي أصفر وأخضر، ثم يربط المتغيرات المزروعة بليمون وأصفر. إذا كانت للمنتج خصائص موجودة أو متغيرات فعالة لا يغطيها Seeder، يتركها دون تغيير حمايةً لتعديلات الموظفين.

إذا كان المنتج موجودًا بنفس `slug`، يتركه الأمر مع جميع متغيراته وتعديلات الموظفين دون تغيير. لذلك يمكن تشغيله أكثر من مرة بأمان، لكنه ليس أمرًا لمزامنة الأسعار الفعلية أو المخزون.

ويمكن تحديد متجر آخر باستخدام `--organization-slug=other-store`. الأمر غير مدمر ويترك أي علامة موجودة تحمل `slug` نفسه دون تعديل.

## العروض والكوبونات التجريبية

لإنشاء عرض تلقائي بنسبة 5% وكوبون `ROYAL10` بنسبة 10%:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_promotions --organization-slug=royal-market
```

ينشئ الأمر السجلات المفقودة فقط، ولا يعدّل عرضًا أو كوبونًا موجودًا حتى لا يستبدل تغييرات الموظفين. يتطلب وجود موظف فعال في المتجر لتسجيل عملية الإنشاء في سجل النشاط، ويمكن تشغيله أكثر من مرة بأمان. كما يستدعيه `seed_e2e` تلقائيًا لتجهيز بيانات تجربة واجهة العروض والدفع.

## بانرات الصفحة الرئيسية التجريبية

لإنشاء بانر مجدول مرتبط بصفحة العروض، مع نسختي WebP لسطح المكتب والهاتف:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_banners --organization-slug=royal-market
```

يولد الأمر صورة المصدر محليًا، ثم يمررها عبر خط معالجة الصور نفسه المستخدم عند الرفع من لوحة الإدارة. ينشئ البانر المفقود فقط ويحافظ على نصوصه وصورته وإعداداته عند إعادة التشغيل، كما يستدعيه `seed_e2e` تلقائيًا لتجربة صفحة إدارة البانرات وظهورها في متجر الزبون.

## جهاز الكاشير ودوره التجريبي

```powershell
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_pos --organization-slug=royal-market
```

ينشئ الأمر جهاز `POS-01` مرتبطًا بالفرع والمستودع الافتراضيين، وينشئ دور `Cashier` ديناميكيًا مع صلاحيات فتح وإغلاق الوردية والبيع والمرتجع. إذا كان الدور موجودًا يضيف صلاحيات POS المفقودة ولا يحذف أي صلاحيات أضيفت يدويًا. الأمر قابل لإعادة التشغيل ولا يكرر الجهاز أو الدور، ويستدعيه `seed_e2e` تلقائيًا.

يستدعي الأمر أيضًا `seed_permissions` لضمان وجود صلاحيتَي الإدارة `pos.view` و`pos.manage_registers` في الكتالوج. لا تسندان تلقائيًا إلى دور `Cashier` لأنهما مخصصتان للمشرف أو المالك، ويمكن إسنادهما إلى أي دور مخصص من صفحة الأدوار. ينشئ اختبار Playwright نقطة `POS-E2E` عبر واجهة الإدارة إذا لم تكن موجودة، ثم يعيد استخدام النقطة نفسها في التشغيل اللاحق.

## أوامر التأسيس الحالية

```powershell
# المؤسسة والفرع والمستودع الافتراضي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py bootstrap_store

# كتالوج الصلاحيات النظامي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_permissions

# شجرة الأقسام التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_categories

# العلامات التجارية التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_brands

# المنتجات ومتغيراتها التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_products

# أرصدة المخزون والحركات الافتتاحية التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_inventory

# جلسات الجرد والتسوية التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_stock_counts --organization-slug=royal-market

# الموردون وفواتير الشراء وحركة الاستلام التجريبية
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_procurement --organization-slug=royal-market

# منطقة التوصيل وسعر الصرف والعميل والطلب المحجوز التجريبي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_orders --organization-slug=royal-market

# عرض تلقائي وكوبون تجريبيان
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_promotions --organization-slug=royal-market

# بانر رئيسي تجريبي مع نسختي WebP لسطح المكتب والهاتف
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_banners --organization-slug=royal-market

# سائق التوصيل والإسناد التجريبي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_delivery --organization-slug=royal-market

# جهاز وإشعار Push تجريبيان غير فعالين ومن دون إرسال خارجي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_notifications --organization-slug=royal-market

# حدث نظام تجريبي لسجل النشاط
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_audit --organization-slug=royal-market

# بيانات تشغيلية للوحة التقارير مع طلب مسلّم ومحصّل عند توفر إسناد
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_reports --organization-slug=royal-market

# مرتجع جزئي تجريبي مع استرداد نقدي وإعادة المنتج الصالح إلى المخزون
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_returns --organization-slug=royal-market

# جهاز الكاشير الافتراضي ودور الكاشير الديناميكي
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py seed_pos --organization-slug=royal-market
```
