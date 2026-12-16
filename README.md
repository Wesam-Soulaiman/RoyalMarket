# RoyalMarket

A full-stack retail operations platform that combines an online storefront, an administration dashboard, inventory and procurement, order fulfillment and delivery, promotions and reporting, and a point-of-sale system.

`Django REST Framework · React · TypeScript · PostgreSQL · Redis · Docker`

> RoyalMarket is currently in pre-production development. Its operational core is implemented and can be evaluated locally. Physical POS hardware integration and production SMS/Firebase credentials are intentionally deferred until the required devices and provider accounts are available.

## Project goals

RoyalMarket targets a single store, branch, and warehouse in its first release. Its data model and authorization boundaries are scoped by `Organization` from the start, allowing the system to evolve into a multi-tenant SaaS product without rebuilding the core domain.

Key engineering characteristics:

- Modular monolith organized into independent business domains, with REST APIs and WebSocket events.
- Fully dynamic roles and permissions instead of behavior tied to hard-coded role names.
- Atomic transactions, inventory reservations, row locking, and idempotency for concurrent orders and sales.
- Tenant-aware data access and an append-only audit trail for sensitive operations.
- Asynchronous image processing with WebP conversion, responsive variants, and lazy loading.
- Database indexes, pagination, and Redis caching on relevant read paths.
- Arabic and English interfaces with complete RTL support, skeleton states, and responsive layouts.
- Backend, frontend, and end-to-end tests, plus a containerized production setup with Caddy and HTTPS.

## Applications

| Application | Responsibility | Development URL |
| --- | --- | --- |
| Admin | Operations, access control, catalog, inventory, orders, and reports | `http://localhost:5173` |
| Customer | Customer-facing PWA storefront and account area | `http://localhost:5174` |
| POS | Cashier shifts, sales, receipts, and returns | `http://localhost:5176` |
| Backend | REST API, WebSocket endpoints, background jobs, and OpenAPI | `http://localhost:8000` |

The delivery workflow is permission-driven within the operations interface. It supports assigned orders, status updates, collection, and live device location through Leaflet and OpenStreetMap.

## Architecture

```mermaid
flowchart LR
    A[Admin React] --> API[Django REST API]
    C[Customer PWA] --> API
    P[POS React] --> API
    D[Delivery workflow] --> API
    A <--> WS[Django Channels]
    API --> PG[(PostgreSQL)]
    API --> R[(Redis)]
    API --> S[(S3-compatible storage)]
    W[Celery Worker] --> PG
    W --> R
    W --> S
```

The backend follows a modular-monolith architecture. Its primary domains live under [`backend/apps`](backend/apps): accounts, organizations, access control, audit, catalog, inventory, procurement, orders, delivery, promotions, reporting, notifications, and POS.

## Implemented capabilities

- Products, variants, SKU and barcode identifiers, units, and piece- or weight-based sales.
- Unlimited nested categories, brands, product options, and multiple product images.
- Excel import and bulk price or quantity updates with validation and preview before applying changes.
- Available and reserved stock, immutable movements, stock counts, adjustments, permissions, and low-stock or expiry alerts.
- Suppliers, purchase invoices, stock receiving, and outstanding amount tracking.
- End-to-end order lifecycle: placement, acceptance, picking, actual weight entry, invoicing, assignment, delivery, and collection.
- Delivery zones with configurable fees, minimum order amounts, and free-delivery thresholds.
- Automatic promotions, coupons, and scheduled homepage banners, with pricing rules evaluated by the server.
- Partial and full returns and refunds for online orders and POS sales.
- Operational, sales, inventory, procurement, and estimated-profit reports with Excel/PDF exports.
- POS shifts, cash movements, barcode scanning, sales, thermal browser receipts, and returns.
- Phone number and password authentication, with OTP used for activation and password recovery.
- Push-notification infrastructure ready for production Firebase credentials.

See the detailed [implementation status](docs/CURRENT_IMPLEMENTATION_STATUS.md) for the current state of every module.

## Technology stack

### Backend

- Python 3.13, Django 5.2 LTS, and Django REST Framework
- PostgreSQL 18, Redis, Celery, Django Channels, and Uvicorn
- uv, Ruff, mypy, pytest, and drf-spectacular

### Frontend

- React 19, TypeScript, Vite, and npm workspaces
- Material UI, TanStack Query, React Hook Form, Zod, and Zustand
- i18next, Leaflet, PWA support, Vitest, Testing Library, and Playwright

### Infrastructure

- Docker and Docker Compose
- Caddy for reverse proxying and automatic HTTPS
- Nginx for serving the frontend applications
- Local filesystem or S3-compatible media storage
- GitHub Actions for automated backend and frontend verification

## Local development

Prerequisites: Git, Docker, and Docker Compose.

```powershell
Copy-Item .env.example .env
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py migrate
docker compose -f compose.yaml -f compose.dev.yaml exec backend uv run --frozen python manage.py bootstrap_store
```

To populate safe, repeatable demonstration data, follow the [seeding guide](docs/SEEDING.md). Test accounts and passwords must never be reused in production.

Docker Compose Watch can keep the container files synchronized during development:

```powershell
docker compose -f compose.yaml -f compose.dev.yaml up --watch
```

## Quality checks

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

Browser tests live in [`frontend/e2e`](frontend/e2e). They cover the order lifecycle, access control, audit history, promotions, POS, real-time connectivity, accessibility behavior, and attaching product images during product creation.

## Review guide and documentation

- [Technical review guide](docs/TECHNICAL_REVIEW_GUIDE.md) — currently written in Arabic
- [Functional requirements](docs/REQUIREMENTS.md) — Arabic
- [Non-functional requirements](docs/NON_FUNCTIONAL_REQUIREMENTS.md) — Arabic
- [Backend technology decisions](docs/BACKEND_TECH_STACK.md) — Arabic
- [Frontend technology decisions](docs/FRONTEND_TECH_STACK.md) — Arabic
- [Coding standards](docs/CODING_STANDARDS.md) — Arabic
- [Production deployment guide](docs/PRODUCTION_DEPLOYMENT.md) — Arabic
- [Product catalog contract](docs/PRODUCT_CATALOG_CONTRACT.md) — Arabic

## Current limitations

- Direct ESC/POS printing, automatic cash-drawer opening, and silent receipt printing require the physical store hardware. The current version prints through the browser.
- SMS and Firebase Push require real provider credentials; no production secrets are committed to this repository.
- Offline POS synchronization is deferred.
- External monitoring and backup providers must be selected according to the final hosting environment.

## Repository structure

```text
RoyalMarket/
├── backend/                 # Django API, domain services, workers, and tests
├── frontend/
│   ├── apps/admin/          # Operations dashboard
│   ├── apps/customer/       # Customer storefront
│   ├── apps/pos/            # Point of sale
│   └── packages/            # Shared API client and UI components
├── infrastructure/          # Caddy and deployment configuration
├── docs/                    # Requirements, architecture, and runbooks
├── compose.yaml
├── compose.dev.yaml
└── compose.prod.yaml
```

This repository is currently intended for professional review and does not include an open-source license.
