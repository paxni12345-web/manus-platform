# ==============================================================================
# Manus Platform — Production API Gateway Image (B49)
# ==============================================================================
# Multi-stage, non-root runtime, uvicorn workers, /healthz healthcheck.

FROM python:3.13-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /build

RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends build-essential libpq-dev && \
    rm -rf /var/lib/apt/lists/* && \
    pip install --no-cache-dir uv

COPY pyproject.toml README.md ./
COPY packages ./packages
COPY apps/api ./apps/api

RUN uv venv /opt/venv && \
    uv pip install --python /opt/venv/bin/python --no-cache -e ".[api]" || \
    uv pip install --python /opt/venv/bin/python --no-cache -e .

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/bin:/bin" \
    PYTHONPATH="/app" \
    API_HOST="0.0.0.0" \
    API_PORT="8000" \
    SERVICE_ROLE="api"

RUN apt-get update -qq && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends curl libpq5 passwd libzstd1 && \
    rm -rf /var/lib/apt/lists/* && \
    /usr/sbin/groupadd --gid 10001 appuser && \
    /usr/sbin/useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY pyproject.toml ./
COPY packages ./packages
COPY apps/api ./apps/api
COPY infra/scripts ./infra/scripts

RUN chmod +x /app/infra/scripts/*.sh && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=25s --retries=5 \
  CMD ["/app/infra/scripts/healthcheck.sh"]

ENTRYPOINT ["/app/infra/scripts/migrate_and_start.sh"]
CMD ["uvicorn", "apps.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
