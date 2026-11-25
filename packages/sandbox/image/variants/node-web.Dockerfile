# Manus Platform — Node Web Sandbox Image Variant
# Includes Node 20, pnpm, vite, and Playwright.

FROM node:20-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PNPM_HOME=/opt/pnpm \
    PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers

ENV PATH="${PNPM_HOME}:${PATH}"

RUN apt-get update -qq && \
    apt-get install -y --no-install-recommends \
      ca-certificates curl tini git jq python3 && \
    corepack enable && \
    corepack prepare pnpm@9.15.0 --activate && \
    npm install -g vite@6.0.7 playwright@1.49.1 && \
    mkdir -p "${PLAYWRIGHT_BROWSERS_PATH}" && \
    npx playwright install chromium --with-deps && \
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
