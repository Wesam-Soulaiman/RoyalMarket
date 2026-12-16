# RoyalMarket

منصة Full Stack لإدارة وتشغيل متجر تجزئة: متجر إلكتروني، لوحة إدارة، مخزون ومشتريات، طلبات وتوصيل، عروض وتقارير، ونظام نقاط بيع.

`Django REST Framework · React · TypeScript · PostgreSQL · Redis · Docker`

> المشروع قيد التطوير قبل الإطلاق الإنتاجي. النواة التشغيلية مكتملة وقابلة للتجربة محليًا، بينما تكامل أجهزة الكاشير الفعلية وبيانات SMS وFirebase الإنتاجية مؤجلة حتى تتوفر الأجهزة والمفاتيح.

## لماذا هذا المشروع؟

بُني RoyalMarket لنطاق متجر واحد وفرع ومستودع واحد في الإصدار الأول، مع عزل البيانات منذ البداية حسب `Organization` حتى يمكن توسيعه لاحقًا إلى نظام SaaS متعدد المستأجرين دون إعادة بناء النواة.

أهم الجوانب الهندسية:

- Modular Monolith بوحدات أعمال مستقلة وREST API وWebSocket للأحداث الفورية.
- أدوار وصلاحيات ديناميكية بالكامل بدل الاعتماد على أسماء أدوار ثابتة.
- معاملات ذرية وحجز مخزون وIdempotency لحماية الطلبات والمبيعات من التكرار والتزامن.
- سجل نشاط للعمليات الحساسة وعزل كامل للبيانات حسب المؤسسة.
- معالجة صور غير متزامنة، وتحويل WebP، وأحجام متعددة، وlazy loading.
- Pagination وفهارس قاعدة بيانات وRedis caching في المسارات المناسبة.
- واجهات عربية وإنجليزية مع RTL، وSkeleton loading، وتصميم متجاوب.
- اختبارات Backend وFrontend وEnd-to-End، وإعداد إنتاج عبر Docker وCaddy وHTTPS.

## التطبيقات

| التطبيق | الوظيفة | رابط التطوير |
| --- | --- | --- |
| Admin | لوحة الإدارة والتقارير والتشغيل | `http://localhost:5173` |
| Customer | متجر الزبون PWA | `http://localhost:5174` |
| POS | الكاشير والورديات والمرتجعات | `http://localhost:5176` |
| Backend | REST API وWebSocket وOpenAPI | `http://localhost:8000` |

واجهة السائق جزء من تدفق التوصيل الحالي، وتعمل على الطلبات المسندة وموقع الجهاز عبر Leaflet/OpenStreetMap.

## البنية المعمارية

```mermaid
flowchart LR
    A[Admin React] --> API[Django REST API]
    C[Customer PWA] --> API
    P[POS React] --> API
    D[Driver UI] --> API
    A <--> WS[Django Channels]
    API --> PG[(PostgreSQL)]
    API --> R[(Redis)]
    API --> S[(S3-compatible storage)]
    W[Celery Worker] --> PG
    W --> R
    W --> S
```

يعتمد Backend بنية Modular Monolith، والوحدات الأساسية موجودة تحت [`backend/apps`](backend/apps): الحسابات، المؤسسات، الصلاحيات، الكتالوج، المخزون، المشتريات، الطلبات، التوصيل، العروض، التقارير، الإشعارات والكاشير.

## المزايا المنفذة

- منتجات ومتغيرات وSKU وباركود ووحدات وبيع بالقطعة أو الوزن.
- أقسام متداخلة غير محدودة العمق وعلامات تجارية وصور متعددة للمنتج.
- استيراد Excel وتحديث جماعي للأسعار والكميات مع تحقق ومعاينة قبل التطبيق.
- مخزون متاح ومحجوز، حركات، جرد وتسويات، صلاحيات وتنبيهات نفاد وصلاحية.
- موردون وفواتير شراء واستلام مخزون وتتبّع مبالغ مستحقة.
- دورة طلب كاملة: إنشاء، قبول، تجهيز، وزن فعلي، فاتورة، إسناد وتوصيل وتحصيل.
- مناطق توصيل ورسوم وحد أدنى وإعفاء من الرسم حسب المنطقة.
- عروض وكوبونات وبانرات مجدولة مع قواعد خصم محسوبة من الخادم.
- مرتجعات واسترداد للطلبات الإلكترونية ولنقاط البيع.
- تقارير تشغيلية ومبيعات ومخزون ومشتريات وربح تقديري وتصدير Excel/PDF.
- POS: ورديات، صندوق، باركود، بيع، فاتورة حرارية ومرتجعات.
- تسجيل برقم الهاتف وكلمة مرور، مع OTP للتفعيل واستعادة كلمة المرور.
- Push Notifications جاهزة للربط بمفاتيح Firebase الحقيقية.

التفاصيل الدقيقة وحالة كل وحدة موجودة في [حالة التنفيذ](docs/CURRENT_IMPLEMENTATION_STATUS.md).

## التقنيات

### Backend

- Python 3.13، Django 5.2 LTS، Django REST Framework
- PostgreSQL 18، Redis، Celery، Django Channels، Uvicorn
- uv، Ruff، mypy، pytest، drf-spectacular

### Frontend

- React 19، TypeScript، Vite، npm workspaces
- Material UI، TanStack Query، React Hook Form، Zod، Zustand
- i18next، Leaflet، PWA، Vitest، Testing Library، Playwright

### Infrastructure

- Docker وDocker Compose
- Caddy للـ reverse proxy وHTTPS، وNginx للواجهات الثابتة
- تخزين محلي أو S3-compatible للوسائط
- GitHub Actions للتحقق الآلي من Backend وFrontend

## تشغيل بيئة التطوير

المتطلبات: Git، Docker وDocker Compose.

```powershell
Copy-Item .env.example .env
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py migrate
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py bootstrap_store
```

لتعبئة بيانات عرض محلية قابلة لإعادة التشغيل بأمان، اتبع [دليل Seeders](docs/SEEDING.md). لا تستخدم حسابات أو كلمات مرور الاختبار في الإنتاج.

يمكن تشغيل البيئة مع المزامنة التلقائية عبر:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml up --watch
```

## التحقق والجودة

### Backend

```powershell
docker compose -p royalmarket-tests -f compose.yaml -f compose.test.yaml run --rm backend-tests
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen ruff check .
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen ruff format --check .
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen mypy .
```

### Frontend

```powershell
Set-Location frontend
npm ci
npm run format:check
npm run typecheck
npm run lint
npm run test
npm run build
```

اختبارات المتصفح موجودة في [`frontend/e2e`](frontend/e2e)، وتشمل دورة الطلب، الصلاحيات، سجل النشاط، العروض، الكاشير، الاتصال الفوري وإضافة صور المنتج أثناء الإنشاء.

## دليل المراجعة

- [دليل المراجعة التقنية](docs/TECHNICAL_REVIEW_GUIDE.md)
- [المتطلبات الوظيفية](docs/REQUIREMENTS.md)
- [المتطلبات غير الوظيفية](docs/NON_FUNCTIONAL_REQUIREMENTS.md)
- [تقنيات Backend](docs/BACKEND_TECH_STACK.md)
- [تقنيات Frontend](docs/FRONTEND_TECH_STACK.md)
- [معايير الكود](docs/CODING_STANDARDS.md)
- [النشر الإنتاجي](docs/PRODUCTION_DEPLOYMENT.md)
- [عقد كتالوج المنتجات](docs/PRODUCT_CATALOG_CONTRACT.md)

## حدود النسخة الحالية

- تكامل ESC/POS وفتح درج النقد والطباعة الصامتة يحتاج أجهزة المتجر الفعلية؛ الطباعة الحالية من المتصفح.
- SMS وFirebase Push يحتاجان مفاتيح مزودين حقيقية ولا يتضمن المستودع أي أسرار إنتاجية.
- مزامنة POS عند انقطاع الإنترنت مؤجلة.
- النسخ الاحتياطي والمراقبة الخارجية يحتاجان اختيار مزود الاستضافة قبل الإطلاق.

## بنية المستودع

```text
RoyalMarket/
├── backend/                 # Django API, domain services, workers and tests
├── frontend/
│   ├── apps/admin/          # Operations dashboard
│   ├── apps/customer/       # Customer storefront
│   ├── apps/pos/            # Point of sale
│   └── packages/            # Shared API client and UI
├── infrastructure/          # Caddy and deployment configuration
├── docs/                    # Requirements, architecture and runbooks
├── compose.yaml
├── compose.dev.yaml
└── compose.prod.yaml
```

هذا المستودع مخصص حاليًا للمراجعة المهنية، ولا يتضمن ترخيصًا مفتوح المصدر.
