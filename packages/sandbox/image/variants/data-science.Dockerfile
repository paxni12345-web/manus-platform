# Manus Platform — Data Science Sandbox Image Variant
# Includes pandas, duckdb, matplotlib, and lightweight jupyter-kernel.

FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg

RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends \
      ca-certificates curl tini git jq && \
    python3 -m pip install --no-cache-dir \
      pandas==2.2.3 \
      duckdb==1.1.3 \
      matplotlib==3.10.0 \
      ipykernel==6.29.5 \
      jupyter-client==8.6.3 \
      openpyxl==3.1.5 && \
    rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 sandbox && \
    useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash sandbox && \
    mkdir -p /workspace /opt/toolserver && \
    chown -R sandbox:sandbox /workspace /opt/toolserver

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

USER sandbox
WORKDIR /workspace
EXPOSE 8081
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
