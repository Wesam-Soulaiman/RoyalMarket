# RoyalMarket

نظام متكامل لإدارة وتشغيل سوبر ماركت، يشمل المتجر الإلكتروني، لوحة الإدارة، المنتجات والمخزون والمشتريات، الطلبات والتوصيل، العروض، التقارير ونظام الكاشير.

## حالة المشروع

المشروع في مرحلة التأسيس التقني `Foundation`.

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
- Nginx
- S3-compatible storage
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
- [Prototype](docs/Prototype_main.html)

## هيكل المشروع المخطط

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
