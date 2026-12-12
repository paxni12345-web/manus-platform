# ==============================================================================
# Manus Platform — Production Agent Worker Image (B49)
# ==============================================================================
# Multi-stage, non-root runtime, worker-only dependencies (no docker.sock).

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
COPY apps/worker ./apps/worker

RUN uv venv /opt/venv && \
    uv pip install --python /opt/venv/bin/python --no-cache -e ".[worker]" || \
    uv pip install --python /opt/venv/bin/python --no-cache -e .

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/bin:/bin" \
    PYTHONPATH="/app" \
    RUN_MIGRATIONS="false" \
    SERVICE_ROLE="worker"

RUN apt-get update -qq && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends libpq5 zstd passwd libzstd1 && \
    rm -rf /var/lib/apt/lists/* && \
    /usr/sbin/groupadd --gid 10001 appuser && \
    /usr/sbin/useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY pyproject.toml ./
COPY packages ./packages
COPY apps/worker ./apps/worker
COPY infra/scripts ./infra/scripts

RUN chmod +x /app/infra/scripts/*.sh && \
    chown -R appuser:appuser /app

USER appuser

ENTRYPOINT ["/app/infra/scripts/wait_for_services.sh", "--"]
CMD ["python", "-m", "apps.worker.main"]
