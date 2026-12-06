# التقنيات المعتمدة للـ Frontend

## 1. هدف الوثيقة

تحدد هذه الوثيقة تقنيات وبنية واجهات نظام السوبر ماركت، وتشمل:

- تطبيق الزبون.
- لوحة إدارة السوبر ماركت.
- نظام الكاشير POS.
- واجهة موظف التوصيل.

يعتمد الاختيار على التقنيات المستخدمة في مشروع `darb-dashboard` السابق، مع إعادة تنظيمها كمشروع Monorepo وإزالة ما لا يتوافق مع Django أو لا يحتاجه النظام في نسخته الأولى.

## 2. القرار الأساسي

ستبنى جميع الواجهات باستخدام:

```text
React
TypeScript
Vite
Material UI
```

سيكون تطبيق الزبون وواجهة السائق تطبيقَي PWA قابلين للتثبيت. تبقى لوحة الإدارة SPA، ويبدأ الكاشير كتطبيق Web ثم يمكن تغليفه بواسطة Tauri إذا تطلب ربط الطابعة ودرج النقود وصولًا مباشرًا إلى نظام التشغيل.

لا يستخدم Next.js في الإصدار الأول، للأسباب التالية:

- توحيد التقنيات بين جميع الواجهات.
- الاستفادة من خبرة ومكونات مشروع `darb-dashboard`.
- تقليل وقت التعلم والصيانة لمهندس واحد.
- المتجر محلي، ولا يعتمد نجاح النسخة الأولى على SEO متقدم.

يمكن إعادة تقييم Next.js مستقبلًا إذا أصبح فهرسة المنتجات العامة في محركات البحث مطلبًا تجاريًا رئيسيًا.

## 3. ملخص الـ Stack

| المجال             | التقنية                               | الاستخدام                                  |
| ------------------ | ------------------------------------- | ------------------------------------------ |
| مكتبة الواجهة      | React 19                              | بناء المكونات والواجهات التفاعلية          |
| اللغة              | TypeScript                            | الأنواع والتحقق أثناء التطوير              |
| أداة البناء        | Vite + SWC                            | التطوير السريع وبناء ملفات الإنتاج         |
| مكونات الواجهة     | Material UI                           | المكونات والثيم ودعم RTL                   |
| CSS-in-JS          | Emotion                               | تنسيق مكونات MUI والثيم                    |
| التوجيه            | React Router                          | المسارات العامة والمحمية والمتداخلة        |
| بيانات الخادم      | TanStack React Query                  | الجلب وCache والتحديث وإدارة حالة الطلبات  |
| HTTP Client        | Axios                                 | الاتصال بـ Django REST API                 |
| النماذج            | React Hook Form                       | إدارة النماذج بكفاءة                       |
| التحقق             | Zod                                   | تحقق واجهة المستخدم وتعريف Schemas         |
| الحالة المحلية     | Zustand                               | السلة والجلسة المحلية وإعدادات الواجهة     |
| الترجمة            | i18next + react-i18next               | العربية والإنجليزية                        |
| الجداول            | Material React Table                  | جداول الإدارة والفلترة والإجراءات          |
| الرسوم             | MUI X Charts                          | تقارير ولوحات المؤشرات                     |
| التاريخ والوقت     | Day.js + MUI Date Pickers             | التواريخ والفلاتر والفترات                 |
| الخرائط            | Leaflet + React Leaflet               | عنوان الزبون والتوصيل                      |
| الإشعارات          | Firebase Web SDK                      | استقبال Push Notifications                 |
| التنبيهات المرئية  | React Toastify                        | رسائل النجاح والخطأ والتنبيه               |
| حالات التحميل      | React Loading Skeleton                | Skeleton متحرك ومتوافق مع الثيم وRTL       |
| PWA                | vite-plugin-pwa                       | التثبيت وService Worker وWeb Manifest      |
| Realtime           | WebSocket قياسي                       | استقبال أحداث الطلبات والتوصيل             |
| سطح المكتب للكاشير | Tauri عند الحاجة                      | الوصول المباشر إلى أجهزة الكاشير           |
| الاختبارات         | Vitest + Testing Library + Playwright | اختبارات الوحدة والتكامل والنظام           |
| التنسيق والجودة    | ESLint + Prettier                     | توحيد الكود واكتشاف الأخطاء                |
| التشغيل            | Docker + Caddy + Nginx                | الحاويات وHTTPS العام وتقديم ملفات الإنتاج |

## 4. تطبيقات الواجهة

### 4.1 تطبيق الزبون

تطبيق React PWA موجه للهواتف أولًا `mobile-first` ويشمل:

- تفعيل رقم الهاتف لأول مرة واستعادة كلمة المرور بواسطة OTP.
- تسجيل الدخول اليومي برقم الهاتف وكلمة المرور.
- إدخال العنوان على الخريطة.
- الصفحة الرئيسية والبنرات.
- الأقسام والعلامات التجارية.
- البحث والفلترة.
- تفاصيل المنتج ومتغيراته.
- المنتجات المباعة بالقطعة أو الوزن.
- السلة والمفضلة.
- الكوبونات والعروض.
- إنشاء الطلب.
- متابعة حالة الطلب.
- سجل الطلبات والفواتير.
- استقبال Push Notifications.
- العربية RTL والإنجليزية LTR.

استخدام MUI لا يعني أن يبدو تطبيق الزبون كلوحة إدارة. يبنى له Theme ومكونات تجارية خاصة مثل:

```text
ProductCard
CategoryCard
PromotionBanner
PriceDisplay
QuantitySelector
WeightSelector
CartSummary
OrderTimeline
AddressMapPicker
```

الحالة التنفيذية الحالية: يعمل التطبيق في `frontend/apps/customer` على المنفذ المحلي `5174`. نُفذت الصفحة الرئيسية والأقسام والبحث وقائمة المنتجات وتفاصيل المنتج والمتغيرات والعروض والسلة والمفضلة، ورحلة حساب الزبون كاملة: تفعيل OTP، وتسجيل الدخول بالهاتف وكلمة المرور، واستعادتها، وصفحة الحساب والخروج. كما نُفذ عنوان المنزل الوحيد على خريطة Leaflet وربطه بمنطقة التوصيل، وCheckout فعلي بالدفع النقدي عند الاستلام مع Quote من الخادم وتطبيق الكوبون وعرض الخصم، وسجل طلبات الزبون، وصفحة تفاصيل الطلب بخط تتبع بصري ومصادر الخصم وتحديث تلقائي للحالات النشطة. وتعرض بطاقات المنتجات شارة العرض التلقائي المستهدف، ونُفذت Push notifications التشغيلية مع تسجيل الجهاز وإدارة الإذن واستقبال الرسالة في المقدمة والخلفية وفتح الطلب المقصود.

### 4.2 لوحة الإدارة

تطبيق React SPA داخلي يشمل:

- Dashboard والتقارير.
- إدارة المنتجات والمتغيرات والصور.
- الأسعار والعملات وسعر الصرف.
- المخزون والحركات والجرد.
- الموردين والمشتريات.
- الطلبات والتجهيز.
- التوصيل والتحصيل.
- الكوبونات والعروض والبنرات.
- المستخدمين والأدوار والصلاحيات.
- الإعدادات وسجل النشاط.

الحالة التنفيذية الحالية: تعمل لوحة Dashboard من بيانات API حقيقية مع فلاتر اليوم والأسبوع والشهر والفترة المخصصة، وبطاقات المبيعات والطلبات والتحصيل، ومخطط يومي، وترتيب المنتجات والأقسام، ومؤشرات المخزون والمشتريات والخصومات والربح التقديري حسب الصلاحية. وتوجد صفحة `/marketing/promotions` لإدارة العروض والكوبونات ونطاقها ومدتها وحدودها وتفعيلها. تستخدم React Query مع Cache الخادم، وتعرض Skeleton وحالات الخطأ وعدم الصلاحية بالعربية RTL والإنجليزية.

تستخدم Material React Table للجداول الكبيرة مع Pagination وFiltering وSorting من الخادم، ولا تحمل جميع السجلات إلى المتصفح دفعة واحدة.

### 4.3 نظام الكاشير POS

يبنى الكاشير باستخدام React وVite مع واجهة منفصلة محسنة للسرعة ولوحة المفاتيح:

- تركيز دائم على حقل الباركود عند الحاجة.
- إضافة المنتج مباشرة بعد المسح.
- البحث بالاسم أو الباركود.
- تعديل الكمية أو الوزن.
- تعليق واستعادة عملية البيع.
- الدفع وتسجيل المبلغ بالليرة.
- المرتجعات.
- واجهة مرتجعات الطلبات منفذة داخل صفحة الطلبات باستخدام MUI وReact Query، وتعرض فقط مع `orders.refund` للطلبات المسلّمة. تدعم الكميات الجزئية، وحالة صالح/تالف، وسبب المرتجع، واسترداد رسم التوصيل للإرجاع الكامل، وتاريخ سندات المرتجع والاسترداد.
- فتح وإغلاق الوردية.
- اختصارات لوحة المفاتيح.
- واجهة مناسبة لشاشة اللمس.

قارئ الباركود يعمل غالبًا كلوحة مفاتيح HID ويرسل الباركود متبوعًا بـ `Enter`. تعالج الواجهة الإدخال السريع دون الحاجة إلى مكتبة خاصة بالقارئ.

يبدأ الكاشير كتطبيق Web online-first. عند اختيار موديل الطابعة ونظام التشغيل يمكن تغليف نفس React app بواسطة Tauri من أجل:

- إرسال أوامر ESC/POS.
- الطباعة دون نافذة المتصفح.
- فتح درج النقود.
- اكتشاف الطابعة أو المنفذ.
- توزيع Windows installer وتحديث التطبيق.

Tauri ليس بديلًا عن Django، وإنما غلاف محلي لتطبيق الكاشير فقط.

### 4.4 واجهة موظف التوصيل

تطبيق React PWA بسيط وموجه للهاتف:

- عرض الطلب المسند للسائق.
- بيانات التواصل والعنوان.
- فتح الموقع على الخريطة.
- بدء التوصيل.
- تسجيل تم التسليم أو تعذر التسليم.
- تسجيل المبلغ المحصل.

لا يحتاج هذا التطبيق إلى وظائف إدارة المخزون أو المنتجات.

## 5. بنية Monorepo

يقترح تنظيم الواجهات على الشكل التالي:

```text
frontend/
├── apps/
│   ├── customer/
│   ├── admin/
│   ├── pos/
│   └── driver/
├── packages/
│   ├── api-client/
│   ├── ui/
│   ├── theme/
│   ├── i18n/
│   ├── shared-types/
│   ├── validation/
│   └── config/
├── package.json
├── package-lock.json
├── tsconfig.base.json
├── eslint.config.js
└── prettier.config.js
```

تستخدم npm workspaces لإدارة التطبيقات والحزم المشتركة، لأن المشروع السابق يعتمد npm و`package-lock.json`.

### قواعد المشاركة

- تشارك `api-client` وعقود API بين جميع التطبيقات.
- تشارك مكونات عامة مثل الأزرار والحوارات والتحميل والأخطاء.
- يمكن أن يكون لكل تطبيق Theme وLayout مختلفان.
- لا يربط تطبيق الزبون مباشرة بمكونات لوحة الإدارة.
- لا توضع قواعد أعمال Backend داخل حزم Frontend المشتركة.

## 6. تنظيم التطبيق الواحد

```text
src/
├── app/
│   ├── providers/
│   ├── router/
│   └── layouts/
├── features/
│   ├── products/
│   ├── orders/
│   ├── inventory/
│   └── auth/
├── components/
├── hooks/
├── store/
├── schemas/
├── types/
├── utils/
└── main.tsx
```

يفضل التنظيم حسب الميزة `feature-based` بدل إنشاء مجلد عالمي ضخم لكل من الصفحات وAPI والأنواع. يمكن أن تحتوي الميزة على:

```text
features/products/
├── api/
├── components/
├── hooks/
├── pages/
├── schemas/
├── types/
└── utils/
```

## 7. Material UI والثيم

يتم بناء Design System صغير فوق Material UI بدل تنسيق كل صفحة بشكل مستقل.

تشمل Theme المشتركة:

- لوحة الألوان.
- Typography العربية والإنجليزية.
- Border radius.
- Spacing.
- Shadows.
- حالات النجاح والتحذير والخطأ.
- تخصيص مكونات MUI المتكررة.
- الوضع الفاتح والداكن عند الحاجة.

يستخدم Emotion Cache مع `stylis-plugin-rtl` عند اختيار العربية. كما يفضل استخدام CSS logical properties:

```text
margin-inline-start
margin-inline-end
padding-inline
border-start-start-radius
```

بدل ربط التنسيق مباشرة باليمين واليسار.

حقول التاريخ في لوحة الإدارة تستخدم مكوّني `DatePickerInput` و`DateTimePickerInput`
المشتركين، المبنيين على `MUI X Date Pickers` و`Day.js` وفق نمط مشروع Darb. يوفّر
`LocalizationProvider` لغة العربية أو الإنجليزية حسب لغة الواجهة، وتستخدم حقول الوقت
نظام 24 ساعة. يمنع استخدام `TextField type="date"` أو `datetime-local` مباشرة داخل
صفحات لوحة الإدارة حتى يبقى الشكل والتعريب والتحقق موحدًا.

جميع حقول الاختيار في التطبيقات الثلاثة تستخدم مكوّني `SearchSelect` و`SearchMultiSelect`
من الحزمة المشتركة `@royalmarket/ui`. يبنى المكوّنان على `MUI Autocomplete`، ويسمحان
بالكتابة لتصفية الخيارات قبل الاختيار، مع دعم RTL والاختيار المتعدد وحالات الخطأ والتحميل.
تضاف الأسماء العربية والإنجليزية والرموز مثل SKU وكود المستودع إلى `keywords` عندما تكون
متاحة، حتى يستطيع المستخدم البحث بأي منها. يمنع إنشاء `TextField select` أو `Select`
تقليدي جديد إلا إذا كان السلوك المطلوب غير قابل للبحث بطبيعته ومبررًا في مراجعة الكود.

## 8. إدارة البيانات والحالة

### 8.1 React Query لبيانات الخادم

تدار بواسطة TanStack React Query:

- المنتجات.
- الأقسام والعلامات التجارية.
- الطلبات.
- المخزون.
- المستخدمون.
- التقارير.
- إعدادات المتجر القادمة من الخادم.

يجب تعريف Query Keys بصورة مركزية ومتسقة:

```text
['products', filters]
['product', productId]
['orders', filters]
['order', orderId]
['inventory', warehouseId, filters]
```

بعد عمليات التعديل تستخدم `invalidateQueries` أو تحديث Cache المدروس، ولا يعاد تحميل الصفحة كاملة.

تحدد `staleTime` و`gcTime` حسب نوع المورد، ولا تستخدم قيمة واحدة لكل النظام. تحتوي Query Keys على المؤسسة والفلاتر والصفحة. بيانات الأقسام والعلامات يمكن أن تبقى Fresh مدة أطول، بينما المخزون وحالة الطلب يعاد التحقق منهما بسرعة، ويظل Backend مصدر القرار النهائي في Checkout وPOS.

### 8.2 Zustand للحالة المحلية

يستخدم Zustand فقط للحالة المحلية مثل:

- سلة الزبون.
- جلسة البيع الحالية في الكاشير.
- فتح وإغلاق Sidebar.
- اللغة والثيم.
- تفضيلات العرض غير الحساسة.

لا ينسخ محتوى React Query إلى Zustand، ولا تستخدم Zustand كقاعدة بيانات بديلة.

يمكن حفظ السلة المحلية غير الحساسة في `localStorage`، لكن يمنع حفظ Access/Refresh Tokens أو بيانات دفع حساسة فيه.

### 8.3 عنوان URL

تحفظ حالات البحث والفلترة والصفحات المناسبة في Query Parameters حتى يمكن:

- مشاركة الرابط.
- العودة إلى نفس نتائج البحث.
- استخدام زر الرجوع في المتصفح بصورة صحيحة.

## 9. الاتصال بالـ Backend

### 9.1 Axios Client

ينشأ Axios instance مشترك يدعم:

- Base URL من Environment Variables.
- `Accept-Language`.
- `withCredentials` عند استخدام Cookies.
- CSRF token.
- Timeout مناسب.
- Request ID.
- معالجة موحدة للأخطاء.
- رفع الملفات وعرض تقدم الرفع عند الحاجة.

لا ينفذ ضغط Gzip مخصص داخل المتصفح إلا إذا أثبت القياس وجود حاجة فعلية؛ Nginx وHTTP compression مسؤولان عن ضغط الاستجابات عادة.

### 9.2 OpenAPI والأنواع

يولد TypeScript API client من OpenAPI الصادر عن Django باستخدام أداة مثل Orval. الهدف هو توليد:

- Request وResponse types.
- API functions.
- React Query hooks أو الأساس اللازم لها.

لا يعاد تعريف نفس استجابة API يدويًا في كل تطبيق.

### 9.3 شكل الأخطاء

تتعامل الواجهة مع بنية أخطاء موحدة:

```json
{
  "data": null,
  "message": "تعذر تنفيذ العملية",
  "errors": {
    "field_name": ["رسالة الخطأ"]
  },
  "request_id": "01H..."
}
```

تظهر أخطاء الحقول داخل النموذج، بينما تظهر الأخطاء العامة كـ Alert أو Toast مناسب.

## 10. النماذج والتحقق

تستخدم React Hook Form مع Zod و`@hookform/resolvers`.

قواعد مهمة:

- تعريف Schema لكل نموذج أو مجموعة نماذج مترابطة.
- إبقاء قيم الأرقام في صورة دقيقة وعدم تحويل الأموال إلى JavaScript floating calculations غير موثوقة.
- إرسال الأموال كسلاسل Decimal عند الحاجة، مثل `"1250.00"`.
- عرض أخطاء Django بجانب الحقول المناسبة.
- دعم القيم العربية والإنجليزية ورسائل التحقق المترجمة.
- منع الإرسال المتكرر أثناء Mutation.

تحقق Zod يحسن تجربة المستخدم، لكنه لا يستبدل تحقق Django.

## 11. الترجمة وRTL

تستخدم:

```text
i18next
react-i18next
i18next-browser-languagedetector
i18next-http-backend
```

يقترح تقسيم ملفات الترجمة حسب المجال:

```text
public/locales/
├── ar/
│   ├── common.json
│   ├── auth.json
│   ├── products.json
│   ├── orders.json
│   ├── inventory.json
│   └── validation.json
└── en/
    ├── common.json
    ├── auth.json
    ├── products.json
    ├── orders.json
    ├── inventory.json
    └── validation.json
```

عند تغيير اللغة يجب تحديث:

- `document.documentElement.lang`.
- `document.documentElement.dir`.
- Emotion RTL cache.
- MUI locale.
- Day.js locale.
- `Accept-Language` في طلبات API.

## 12. React Router والصلاحيات

تقسم المسارات إلى:

```text
public routes
authentication routes
protected routes
permission-protected routes
error routes
```

تستخدم Route Guards لتحسين تجربة المستخدم، لكن الحماية الحقيقية تبقى داخل Django.

أمثلة:

```text
RequireAuth
RedirectIfAuthenticated
RequirePermission
AuthBoundary
```

لا يستخدم `RequireRole` ولا تفحص الواجهة أسماء مثل `manager` أو `cashier`؛ لأن الأدوار ديناميكية ويمكن للمتجر إنشاؤها وتسميتها. تعتمد المسارات والأزرار والإجراءات حصريًا على أكواد الصلاحيات القادمة من Backend، مثل `orders.accept` أو `inventory.adjust`.

يجب تحميل الصفحات الكبيرة Lazy Loading عبر `React.lazy` أو آلية مناسبة في Router لتقليل حجم الحزمة الأولى.

## 13. الجداول والتقارير

تستخدم Material React Table في لوحة الإدارة مع:

- Server-side pagination.
- Server-side filtering.
- Server-side sorting.
- Column visibility.
- إجراءات مرتبطة بالصلاحيات.
- Mobile cards view للجداول غير المناسبة للهاتف.
- Empty، loading وerror states واضحة.

تستخدم MUI X Charts للتقارير الأساسية:

- المبيعات اليومية والأسبوعية والشهرية.
- عدد الطلبات ومتوسط قيمتها.
- أكثر المنتجات والأقسام مبيعًا.
- استخدام الكوبونات.
- أداء التوصيل والتحصيل.

التقارير الكبيرة وملفات التصدير تنشأ في Backend عبر Celery، ولا تعالج بالكامل داخل المتصفح.

## 14. الخرائط

تستخدم Leaflet وReact Leaflet من أجل:

- اختيار موقع منزل الزبون.
- عرض العلامة ومعلومات العنوان.
- عرض موقع الطلب للسائق.
- عرض مناطق التوصيل عند الحاجة.

يجب عزل Tile Provider خلف إعداد مركزي وعدم تثبيت رابط المزود داخل المكونات. تحفظ الإحداثيات كأرقام `latitude` و`longitude` وترسل إلى Django.

التنفيذ الحالي يستخدم `leaflet@1.9.4` و`react-leaflet@5` بنفس نمط مشروع Darb. يضبط المزود مركزيًا عبر `VITE_MAP_TILE_URL` و`VITE_MAP_TILE_ATTRIBUTION`، ويستخدم OpenStreetMap افتراضيًا أثناء التطوير مع إبقاء زر Google Maps للملاحة الخارجية.

يوفر `MyLocationProvider` حالة مشتركة للموقع والإذن والأخطاء. فتح الموظف لنافذة خريطة الطلب هو الفعل الصريح الذي يبدأ مراقبة الموقع عبر `watchPosition`، فتتحدث علامة موقعه أثناء الحركة، ويوقف `clearWatch` المراقبة فور إغلاق النافذة أو إزالة المزوّد. تبقى الإحداثيات في ذاكرة المتصفح ولا ترسل إلى الخادم في هذه المرحلة.

لا تستخدم مكتبة خرائط لحساب قيمة التوصيل؛ المنطقة والرسوم يحددهما Backend.

## 15. PWA وService Worker

يستخدم `vite-plugin-pwa` لإنشاء:

- Web App Manifest.
- أيقونات التطبيق.
- Service Worker.
- Install prompt المناسب.
- صفحة Offline أساسية.
- تحديثات التطبيق.

في الإصدار الأول يسمح بتخزين:

- ملفات JavaScript وCSS.
- الخطوط والأيقونات.
- صور ثابتة عامة ضمن سياسة واضحة.

لا تخزن استجابات API الحساسة أو بيانات الطلبات والمخزون داخل Service Worker Cache. وجود PWA لا يعني دعم البيع أو تنفيذ الطلب Offline.

## 16. Push Notifications

يستخدم الجزأين الرسميين الأدنى `@firebase/app` و`@firebase/messaging` فقط، مع Service Worker مخصص يخرج في جذر البناء باسم `firebase-messaging-sw.js`. لا تضاف حزمة Firebase الشاملة حتى لا تسحب خدمات غير مستخدمة مثل Firestore.

تتولى الواجهة:

- طلب إذن الإشعارات بعد ضغط الزبون صراحة على زر التفعيل في صفحة الحساب، ولا يظهر Prompt تلقائيًا عند فتح الموقع.
- تسجيل Firebase Installation ID (FID) في Django بعد نجاح التسجيل الحديث، بدل Registration Token القديم.
- مزامنة FID تلقائيًا عند وجود إذن سابق، وتحديث اللغة ووقت آخر ظهور دون تكرار الجهاز.
- فتح صفحة الطلب الصحيحة عند الضغط على الإشعار.
- تعطيل FID في Django وإلغاء تسجيله من Firebase عند إيقاف الإشعارات أو تسجيل الخروج.
- عرض Snackbar للإشعار أثناء فتح الموقع، ثم إبطال Cache الطلبات في React Query لجلب الحالة المحدثة.

يحفظ المتصفح محليًا قرار الإيقاف الصريح فقط حتى لا يعيد تفعيل الجهاز تلقائيًا في الزيارة التالية. لا يحفظ FID أو أي سر في `localStorage`.

لا ترسل الواجهة إشعارات مباشرة؛ الإرسال يتم من Django بواسطة Firebase Admin SDK.

تعد قيم `VITE_FIREBASE_*` وإعداد VAPID قيمًا عامة خاصة بتطبيق الويب. أما Service Account أو Application Default Credentials فتبقى في الخادم فقط ولا تدخل صورة الواجهة أو مستودع Git.

## 17. Realtime

تستخدم WebSocket القياسي أو مكتبة صغيرة تدعم إعادة الاتصال، وليس Socket.IO.

يتضمن العميل:

- إعادة اتصال تدريجية `exponential backoff`.
- Heartbeat أو اكتشاف انقطاع الاتصال.
- إعادة المصادقة بعد انتهاء الجلسة.
- إبطال React Query cache عند وصول حدث.
- منع تطبيق الحدث المكرر أكثر من مرة.

يجب أن تحتوي الأحداث على أقل قدر مطلوب من البيانات. بعد وصول حدث مهم يمكن جلب الحالة المحدثة من REST API بدل اعتبار WebSocket مصدر الحقيقة.

## 18. المصادقة والأمان

- تستخدم تطبيقات المتصفح Cookies آمنة و`HttpOnly` مع CSRF.
- لا تحفظ Tokens الحساسة في `localStorage`.
- لا يستخدم `crypto-js` لجعل التخزين غير الآمن آمنًا ظاهريًا.
- لا تعرض عناصر الإدارة التي لا يملك المستخدم صلاحيتها، مع بقاء التحقق النهائي في Backend.
- يمنع استخدام `dangerouslySetInnerHTML` إلا لحاجة موثقة وبعد التنقية.
- تتحقق الواجهة من نوع وحجم الملفات قبل رفعها، ويعيد Backend التحقق منها.
- لا تدرج Firebase server credentials أو مفاتيح سرية داخل Vite environment variables.
- أي متغير يبدأ بـ `VITE_` يعد عامًا ويمكن للمستخدم رؤيته.

## 19. الأداء

تعتمد الممارسات التالية:

- Route-level code splitting.
- Lazy loading للمكونات الثقيلة مثل الخرائط والرسوم.
- تحميل الصور عند الاقتراب من العرض.
- استخدام صور WebP وأحجام مناسبة عبر `srcset` أو مصدر مكافئ.
- تحديد `width` و`height` أو `aspect-ratio` للصور لمنع Layout Shift.
- استخدام Lazy Loading للصور خارج الجزء المرئي وعدم استخدامه لصورة LCP الرئيسية.
- عرض Skeleton Loading مطابق تقريبًا لأبعاد البطاقة أو الجدول أو صفحة التفاصيل أثناء التحميل الأولي.
- Virtualization فقط عند وجود قوائم كبيرة فعلًا.
- Debounce للبحث.
- Pagination من الخادم.
- React Query stale times مناسبة لطبيعة البيانات.
- إبطال Cache المتأثرة بعد Mutation وعدم الاعتماد على بيانات مخزون أو سعر قديمة لتأكيد العملية.
- عدم الإفراط في `useMemo` و`useCallback` دون قياس.
- تحليل حجم Build دوريًا.

يجب إعطاء تطبيق الزبون أولوية خاصة للأداء على أجهزة Android المتوسطة واتصالات الهاتف البطيئة.

## 20. إمكانية الوصول

يجب الالتزام على الأقل بالممارسات التالية:

- استخدام عناصر HTML الدلالية.
- التنقل الكامل بلوحة المفاتيح في لوحة الإدارة والكاشير.
- Focus states واضحة.
- Labels لجميع الحقول.
- نص بديل للصور المهمة.
- Contrast مناسب.
- عدم الاعتماد على اللون وحده لنقل الحالة.
- دعم تكبير النص.
- رسائل أخطاء مفهومة ومقروءة بواسطة قارئ الشاشة.
- استخدام `aria-busy` في مناطق التحميل، وإيقاف أو تخفيف حركة Skeleton عند تفعيل `prefers-reduced-motion`.

## 21. الاختبارات

### 21.1 Unit وComponent Tests

```text
Vitest
React Testing Library
@testing-library/user-event
```

تستخدم لاختبار:

- مكونات السعر والعملة.
- محدد الكمية والوزن.
- Forms وZod schemas.
- صلاحيات إظهار الإجراءات.
- Zustand stores.
- Hooks غير المرتبطة بالشبكة.

### 21.2 API Mocking

يستخدم MSW لمحاكاة API في الاختبارات وبيئات التطوير المعزولة دون تكرار Mock لكل Axios call.

### 21.3 End-to-End

يستخدم Playwright لاختبار التدفقات الحرجة:

```text
تسجيل دخول الزبون
→ إضافة منتجات إلى السلة
→ تحديد العنوان
→ إنشاء الطلب
→ ظهور الطلب في الإدارة
→ تجهيزه وتسجيل الوزن
→ تعيينه للسائق
→ تسجيل التسليم والتحصيل
```

كما يختبر:

- مسح الباركود والبيع.
- فتح وإغلاق وردية الكاشير.
- المرتجعات.
- تطبيق كوبون وعرض.
- الصلاحيات.
- التبديل بين العربية والإنجليزية.

السيناريو الأساسي منفذ في `frontend/e2e/order-lifecycle.spec.ts` ويستخدم ثلاثة Browser Contexts مستقلة حتى لا تتداخل Session Cookies الخاصة بالزبون والمدير والسائق. يجهز `global-setup.ts` البيانات المخصصة بواسطة `seed_e2e`، وتُحفظ Screenshot وTrace وVideo عند الفشل فقط.

أوامر التشغيل:

```text
npm run test:e2e:install
npm run test:e2e
npm run test:e2e:headed
```

## 22. ESLint وPrettier وTypeScript

تستخدم TypeScript بوضع `strict`. ويعتمد:

```text
ESLint
typescript-eslint
eslint-plugin-react-hooks
eslint-plugin-react-refresh
Prettier
```

أوامر العمل الأساسية:

```text
npm run dev
npm run build
npm run lint
npm run typecheck
npm run test
npm run test:e2e
npm run format
npm run format:check
```

يجب أن تفشل CI إذا فشل TypeScript أو ESLint أو الاختبارات أو Build.

## 23. Docker والإنتاج

### 23.1 التطوير

يكون لكل تطبيق Vite خدمة Docker عند الحاجة، مع:

- Hot Module Replacement.
- ربط ملفات المصدر عبر Volume.
- Volume منفصل لـ `node_modules`.
- Proxy إلى Django داخل شبكة Docker.

### 23.2 الإنتاج

يستخدم Multi-stage Docker build:

```text
Node LTS image
→ npm ci
→ npm run build
→ نسخ dist إلى Nginx image
```

يقدم Nginx كل تطبيق داخل حاويته، ويوجه Caddy الدومينات العامة إليها:

```text
shop.example.com     تطبيق الزبون
admin.example.com    لوحة الإدارة وواجهة موظف التوصيل
pos.example.com      الكاشير Web
```

يجب إعداد `try_files` لكل SPA حتى تعمل مسارات React Router بعد تحديث الصفحة مباشرة.

## 24. الحزم الأساسية المقترحة

```text
react
react-dom
react-router-dom
@mui/material
@mui/icons-material
@mui/x-charts
@mui/x-date-pickers
@emotion/react
@emotion/styled
@emotion/cache
stylis
stylis-plugin-rtl
@tanstack/react-query
axios
react-hook-form
@hookform/resolvers
zod
zustand
i18next
react-i18next
i18next-browser-languagedetector
i18next-http-backend
material-react-table
dayjs
leaflet
react-leaflet
firebase
react-toastify
react-loading-skeleton
vite-plugin-pwa
```

حزم التطوير والاختبار:

```text
typescript
vite
@vitejs/plugin-react-swc
eslint
typescript-eslint
prettier
vitest
@testing-library/react
@testing-library/user-event
msw
playwright
```

تثبت أحدث Patch versions المتوافقة وتثبت داخل `package-lock.json`. لا تنسخ أرقام الإصدارات من المشروع السابق بصورة عمياء عند بدء المشروع الجديد.

## 25. حزم مؤجلة أو غير معتمدة

- `socket.io-client`: يستبدل بـ WebSocket متوافق مع Django Channels.
- `crypto-js`: لا يستخدم لحماية Tokens داخل تخزين المتصفح.
- `FullCalendar`: يؤجل حتى نحتاج جدولة توصيل أو ورديات متقدمة.
- `react-color`: غير مطلوب حاليًا؛ تستخدم شاشة البانرات منتقي الألوان الأصلي `input[type=color]` مع حقل Hex متوافق مع Material UI، ويمكن اعتماد مكتبة أوسع لاحقًا إذا احتجنا لوحة ألوان متقدمة.
- `export-to-csv`: يستخدم للبيانات الصغيرة فقط؛ التقارير الكبيرة يولدها Backend.
- Next.js: غير معتمد في الإصدار الأول.
- Redux: غير مطلوب مع React Query وZustand.
- تطبيق React Native: مؤجل حتى توجد حاجة مؤكدة للنشر في متاجر التطبيقات.
- Offline POS synchronization: مؤجل إلى مرحلة لاحقة.

## 26. الخلاصة التنفيذية

الـ Frontend المعتمد هو:

```text
React 19
TypeScript
Vite + SWC
Material UI + Emotion
React Router
TanStack React Query
Axios
React Hook Form + Zod
Zustand
i18next
Material React Table
MUI X Charts
Leaflet
Firebase Web SDK
vite-plugin-pwa
WebSocket
Vitest + Playwright
Docker + Caddy + Nginx
```

يوحد هذا الاختيار خبرة المشروع السابق عبر الواجهات الأربع، مع إبقاء قواعد الأعمال والبيانات الحساسة في Django، وتوفير أساس قابل للتوسع إلى فروع ومؤسسات متعددة مستقبلًا.
