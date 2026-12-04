# Production deployment

This document covers the production-only configuration that is already enforced by the repository. It intentionally does not contain real secrets.

## 1. Create the production environment file

Copy `.env.production.example` to `.env.production`, then replace every value containing `example` or `replace-with`.

The production settings refuse to start when:

- `APP_ENV` is not `production`.
- the Django secret is missing, known to be unsafe, or shorter than 50 characters.
- the E2E seeder is enabled.
- hosts are unrestricted or CSRF trusted origins are absent.
- the real SMS provider is not configured.
- the selected media storage configuration is inconsistent.

Do not commit `.env.production`; it is ignored by Git.

## 2. Choose media storage

### Persistent Docker volume

Use this for the first single-server deployment:

```dotenv
STORAGE_BACKEND=filesystem
```

Product and banner images are stored in the `media_data` Docker volume. Backend and Celery have write access, while the three Nginx frontend containers mount the same volume read-only and serve `/media/` with long-lived cache headers.

This is free and persistent across container recreation, but it is tied to one server. Deleting the Docker volume deletes the uploaded images.

### S3-compatible storage

Use this when the application moves to multiple servers or an external object-storage service:

```dotenv
STORAGE_BACKEND=s3
S3_ENDPOINT_URL=https://storage.example.com
S3_BUCKET_NAME=royal-market
S3_ACCESS_KEY=replace-with-real-access-key
S3_SECRET_KEY=replace-with-real-secret-key
S3_PUBLIC_BASE_URL=https://cdn.example.com/royal-market/
```

For AWS IAM roles, access and secret keys may both remain empty. With a custom endpoint, `S3_PUBLIC_BASE_URL` is mandatory so browsers do not receive an internal container URL.

## 3. Validate Compose

Until `.env.production` exists, the template can be used only for structural validation:

```powershell
$env:PRODUCTION_ENV_FILE = ".env.production.example"
docker compose --env-file .env.production.example -f compose.yaml -f compose.prod.yaml config --quiet
Remove-Item Env:PRODUCTION_ENV_FILE
```

The production override adds restart policies and a one-shot `migrate` service. Backend and Celery start only after database migrations finish successfully.

## 4. Run backend checks safely

Backend tests must not run inside the live development backend container, because that container exports development settings and connects to the live Celery broker. Use the isolated test service instead:

```powershell
./scripts/test-backend.ps1
```

The test service forces `config.settings.testing` and starts a temporary PostgreSQL 18 container under the separate `royalmarket-tests` Compose project. Cache, storage and Channels remain in memory, and Celery tasks execute eagerly without reaching the development worker. The E2E seeder is allowed only inside this disposable test environment. The temporary database uses `tmpfs`, so it never touches development data or a persistent Docker volume.

The script uses the explicit `royalmarket-tests` project name and always removes its temporary containers after the run. The equivalent manual commands are:

```powershell
docker compose -p royalmarket-tests -f compose.yaml -f compose.test.yaml run --rm backend-tests
docker compose -p royalmarket-tests -f compose.yaml -f compose.test.yaml down --volumes
```

## 5. Configure DNS and firewall

Create DNS `A` records pointing the three host names to the production server public IPv4 address. Add `AAAA` records only when IPv6 is configured on the server.

```text
shop.example.com   -> production server
admin.example.com  -> production server
pos.example.com    -> production server
```

Set the same host names in `.env.production` without a protocol, port or path. Allow inbound TCP ports `80` and `443`; UDP `443` enables HTTP/3. PostgreSQL, Redis and Django remain available only inside the Docker network.

## 6. Automatic HTTPS and routing

The production override runs the official `caddy:2.11.9-alpine` image. Caddy redirects HTTP to HTTPS, obtains and renews public certificates automatically, and persists its certificate state in `caddy_data`. Do not delete that volume during normal deployments.

Routing is host-based:

```text
STOREFRONT_DOMAIN -> customer React application
ADMIN_DOMAIN      -> admin and delivery React application
POS_DOMAIN        -> POS React application
```

On all three domains, `/api/` and `/health/` go directly to Django. On the admin domain, `/ws/` goes directly to Django Channels. This preserves the original HTTPS scheme and supports WebSocket upgrades without another proxy hop.

Caddy adds HSTS, MIME sniffing protection, frame protection and a strict referrer policy. Access logs are JSON on stdout. All production containers use Docker log rotation with five files of at most 10 MB each.

## 7. Build and launch

Run these commands from the repository root after completing `.env.production` and DNS:

```powershell
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml config --quiet
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml build
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml up -d
```

The one-shot `migrate` container applies migrations first. Backend, the frontends and Caddy start only after their dependencies are healthy. Caddy is the only service that publishes public ports.

## 8. Verify the deployment

```powershell
curl.exe -I https://shop.example.com/
curl.exe -I https://admin.example.com/
curl.exe -I https://pos.example.com/
curl.exe https://shop.example.com/health/ready/
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml ps
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml logs --tail 100 proxy backend worker
```

Expected results:

- all three public applications return `200` over HTTPS;
- HTTP requests redirect to HTTPS;
- `/health/ready/` reports both database and Redis as healthy;
- the browser receives a valid public certificate;
- no database or Redis port is reachable from outside the server.

Do not repeatedly start the production configuration with public domain names before DNS points to the server. Certificate authorities enforce issuance rate limits.
