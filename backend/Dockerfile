# syntax=docker/dockerfile:1.7

FROM ghcr.io/astral-sh/uv:0.13.7-python3.13-trixie-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN apt-get update \
    && apt-get install --yes --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system royalmarket \
    && useradd --system --gid royalmarket --create-home royalmarket

COPY pyproject.toml uv.lock ./


FROM base AS development

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

COPY . .

EXPOSE 8000

CMD ["uv", "run", "--frozen", "uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8000", "--reload"]


FROM base AS production

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

COPY --chown=royalmarket:royalmarket . .

# Docker copies these ownership details into a newly-created named volume. This
# lets the non-root production user persist locally stored media safely.
RUN mkdir -p /app/media /app/staticfiles \
    && chown -R royalmarket:royalmarket /app/media /app/staticfiles

USER royalmarket

EXPOSE 8000

CMD ["uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
