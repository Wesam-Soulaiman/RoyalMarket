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

## Remaining deployment layer

The public reverse proxy, real domains and automatic HTTPS are the next production step. The application containers currently expose ports only to the internal Docker network by design.
