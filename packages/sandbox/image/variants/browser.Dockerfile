# Manus Platform — Browser-Only Sandbox Image Variant (Chromium + Playwright)
# No LibreOffice or heavy data-science stack.

FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers

RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends \
      ca-certificates curl tini git unzip jq && \
    python3 -m pip install --no-cache-dir playwright==1.49.1 httpx==0.28.1 && \
    mkdir -p "${PLAYWRIGHT_BROWSERS_PATH}" && \
    python3 -m playwright install chromium --with-deps && \
    chmod -R a+rX "${PLAYWRIGHT_BROWSERS_PATH}" && \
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
