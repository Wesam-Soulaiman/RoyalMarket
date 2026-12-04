# RoyalMarket

نظام متكامل لإدارة وتشغيل سوبر ماركت، يشمل المتجر الإلكتروني، لوحة الإدارة، المنتجات والمخزون والمشتريات، الطلبات والتوصيل، العروض، التقارير ونظام الكاشير.

## حالة المشروع

اكتمل البناء الوظيفي الأساسي لـ `Online MVP`، ويجري حاليًا تنفيذ مرحلة الاختبار وتجهيز الإطلاق الأول. تعمل دورة الطلب من متجر الزبون حتى التجهيز والفاتورة والتوصيل والتحصيل عبر Docker.

سيتم إطلاق المتجر الإلكتروني أولًا، ثم إضافة نظام الكاشير، مع بناء النظام منذ البداية بطريقة قابلة للتوسع والتحول مستقبلًا إلى SaaS.

## مكونات النظام

- تطبيق الزبون PWA.
- لوحة إدارة السوبر ماركت.
- واجهة موظف التوصيل.
- نظام الكاشير POS.
- Backend مركزي.
- قاعدة بيانات ومخزون موحدان.

## التقنيات الأساسية

### Backend

- Python 3.13
- Django 5.2 LTS
- Django REST Framework
- PostgreSQL 18
- Redis
- Celery وCelery Beat
- Django Channels
- Uvicorn

### Frontend

- React
- TypeScript
- Vite
- Material UI
- TanStack React Query
- React Hook Form وZod
- Zustand
- i18next
- Leaflet
- PWA

### Infrastructure

- Docker
- Docker Compose
- Caddy 2.11.9 للـ Reverse Proxy العام وHTTPS التلقائي
- Nginx لتقديم تطبيقات React الثابتة داخل الحاويات
- Silo محليًا بواجهة S3/MinIO-compatible، مع دعم أي S3-compatible storage في الإنتاج
- Firebase Cloud Messaging

## البنية المعمارية

يعتمد المشروع بنية Modular Monolith مقسمة إلى وحدات أعمال مستقلة، مع REST API وWebSocket للأحداث الفورية.

يدعم التصميم في الإصدار الأول:

- مؤسسة واحدة.
- فرعًا واحدًا.
- مستودعًا واحدًا.

مع إبقاء البيانات معزولة حسب المؤسسة تمهيدًا للتحول إلى SaaS.

## الوثائق

- [المتطلبات الوظيفية](docs/REQUIREMENTS.md)
- [المتطلبات غير الوظيفية](docs/NON_FUNCTIONAL_REQUIREMENTS.md)
- [تقنيات Backend](docs/BACKEND_TECH_STACK.md)
- [تقنيات Frontend](docs/FRONTEND_TECH_STACK.md)
- [معايير الكود](docs/CODING_STANDARDS.md)
- [خارطة التنفيذ](docs/IMPLEMENTATION_ROADMAP.md)
- [تجهيز ونشر بيئة الإنتاج](docs/PRODUCTION_DEPLOYMENT.md)
- [Prototype](docs/Prototype_main.html)

## تشغيل بيئة التطوير

بعد تجهيز ملف `.env`، تشغل الخدمات ولوحة الإدارة بالأمر التالي من جذر المشروع:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml up --watch
```

تستخدم بيئة التطوير **Docker Compose Watch** لمزامنة تغييرات `frontend` و`backend` إلى نظام ملفات الحاويات بدل ربط مجلدات Windows مباشرة. هذا يحافظ على Hot Reload ويتجنب أخطاء `EIO` واختلاف ملفات `node_modules` بين Windows وLinux. عند الرغبة بالتشغيل في الخلفية دون المراقبة يمكن استخدام `up -d`، ثم تشغيل `docker compose -f compose.yaml -f compose.dev.yaml watch --no-up` في نافذة طرفية أخرى.

تتوفر لوحة الإدارة على:

```text
http://localhost:5173
```

تتوفر واجهة إدارة التخزين المحلي على `http://localhost:9001`، بينما تقدم الملفات العامة من `http://localhost:9000`. يستخدم اسم المستخدم وكلمة المرور القيمتين `MINIO_ROOT_USER` و`MINIO_ROOT_PASSWORD` من ملف `.env`.

يتصل Vite بـ Django عبر Proxy داخلي، لذلك تستخدم المصادقة Session Cookies وCSRF دون تخزين Access Token داخل المتصفح. يستخدم OTP لتفعيل رقم الهاتف لأول مرة واستعادة كلمة المرور فقط، بينما يتم تسجيل الدخول اليومي برقم الهاتف وكلمة المرور. يعتمد إرسال OTP على `OTP_PROVIDER` المحدد في ملف `.env`.

أوامر التحقق الخاصة بالواجهة تنفذ من مجلد `frontend`:

```powershell
npm run format:check
npm run typecheck
npm run lint
npm run test
npm run build
```

لاختبار دورة الطلب الكاملة بواسطة Playwright، ثبّت متصفح الاختبار مرة واحدة ثم شغّل الاختبار مع بقاء بيئة Docker Compose Watch فعالة:

```powershell
cd frontend
npm run test:e2e:install
npm run test:e2e
```

يجهز الاختبار حسابات مخصصة للزبون والمدير والسائق عبر `seed_e2e`، ثم يختبر دورة طلب حقيقية عبر القبول والتجهيز والفاتورة والتوصيل والتحصيل. تغطي السيناريوهات أيضًا منع التكرار، ونفاد المخزون، والوزن الفعلي وحذف منتج، وإلغاء الطلب، وتعذر التوصيل، مع التحقق من الحجوزات والمبالغ النهائية. لا يعمل Seeder في بيئة لا تسمح صراحة بالقيمة `E2E_SEED_ENABLED=true`، ويجب إبقاء هذه القيمة معطلة في الإنتاج.

تتضمن لوحة الإدارة حاليًا تسجيل الدخول برقم الهاتف وكلمة المرور، وتفعيل الحساب واستعادة كلمة المرور بواسطة OTP، والعربية والإنجليزية وRTL، واختيار المؤسسة، والحماية حسب أكواد الصلاحيات الديناميكية، وهيكل التنقل، وواجهة Dashboard الأساسية. كما تتضمن إدارة الأقسام المتداخلة والعلامات التجارية والمنتجات وخياراتها ومتغيراتها وصورها المتعددة، مع معالجة الصور في الخلفية إلى أحجام WebP محسنة.

## هيكل المشروع

```text
RoyalMarket/
├── backend/
├── frontend/
│   ├── apps/
│   │   ├── admin/
│   │   ├── customer/
│   │   ├── driver/
│   │   └── pos/
│   └── packages/
├── infrastructure/
├── docs/
├── compose.yaml
├── compose.dev.yaml
└── README.md
