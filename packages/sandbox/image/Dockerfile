# ==============================================================================
# Manus Platform — Hardened Linux Sandbox Image (B07)
# ==============================================================================
# Build context: repo root (matches `make sandbox-image`) — toolserver code is copied from packages/
# Contains: Ubuntu 22.04, Python 3.12, Node 20, Chromium + Playwright, ffmpeg,
# LibreOffice, pandoc, ImageMagick, git, ripgrep, Thai fonts, non-root user.

FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
    MPLBACKEND=Agg

# System utilities, build essentials for PPA/pip, media & document tools
RUN apt-get update -qq && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
      software-properties-common \
      ca-certificates \
      curl \
      gnupg \
      tini \
      git \
      ripgrep \
      ffmpeg \
      pandoc \
      imagemagick \
      libreoffice-writer \
      libreoffice-calc \
      libreoffice-impress \
      unzip \
      jq && \
    add-apt-repository -y ppa:deadsnakes/ppa && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get update -qq && \
    apt-get install -y --no-install-recommends \
      nodejs \
      python3.12 \
      python3.12-venv \
      python3.12-dev && \
    npm install -g npm@11.21.3 && \
    cd "$(npm root -g)/npm/node_modules/tar" && \
    rm -rf ./* && \
    curl -fsSL https://registry.npmjs.org/tar/-/tar-7.5.24.tgz | tar -xz --strip-components=1 && \
    cd / && \
    npm cache clean --force && \
    ln -sf /usr/bin/python3.12 /usr/local/bin/python3 && \
    ln -sf /usr/bin/python3.12 /usr/local/bin/python && \
    curl -fsSL https://bootstrap.pypa.io/get-pip.py | python3.12 - --no-cache-dir --no-setuptools --no-wheel && \
    rm -rf /var/lib/apt/lists/*

# Thai & Unicode fonts (Noto Sans Thai, Sarabun, fonts-thai-tlwg)
COPY packages/sandbox/image/install_fonts.sh /tmp/install_fonts.sh
RUN chmod +x /tmp/install_fonts.sh && \
    /tmp/install_fonts.sh && \
    rm -f /tmp/install_fonts.sh

# Python sandbox & toolserver runtime packages
COPY packages/sandbox/image/requirements.txt /tmp/requirements.txt
RUN python3 -m pip install --no-cache-dir -r /tmp/requirements.txt && \
    rm -f /tmp/requirements.txt && \
    # pip ships a CycloneDX SBOM that lists its *vendored* setuptools 70.3.0; Trivy reports it as an
    # installed package (CVE-2025-47273). It is metadata only, so drop it (no behaviour change).
    find /usr/local/lib/python3.12/dist-packages/pip/_vendor -name 'bom.cdx.json' -delete

# Playwright Chromium + OS deps in shared read-only browser cache
RUN mkdir -p "${PLAYWRIGHT_BROWSERS_PATH}" && \
    python3 -m playwright install chromium --with-deps && \
    chmod -R a+rX "${PLAYWRIGHT_BROWSERS_PATH}" && \
    rm -rf /var/lib/apt/lists/*

# Non-root user (`sandbox`, UID/GID 10001) + writable workspace mountpoint
RUN groupadd --gid 10001 sandbox && \
    useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash sandbox && \
    mkdir -p /workspace /opt/toolserver && \
    chown -R sandbox:sandbox /workspace /opt/toolserver

# Toolserver runtime (PYTHONPATH=/opt/toolserver:/app in entrypoint.sh) and the
# shared packages it imports: contracts (pydantic models) and security.path_guard.
# The package __init__ files are intentionally empty here: the real ones are barrels
# that import the host-side manager/providers, which do not belong in the sandbox.
RUN mkdir -p /opt/toolserver/packages/sandbox /opt/toolserver/packages/security && \
    touch /opt/toolserver/packages/sandbox/__init__.py /opt/toolserver/packages/security/__init__.py && \
    chown -R sandbox:sandbox /opt/toolserver
COPY --chown=sandbox:sandbox packages/sandbox/toolserver /opt/toolserver/packages/sandbox/toolserver
COPY --chown=sandbox:sandbox packages/contracts /opt/toolserver/packages/contracts
COPY --chown=sandbox:sandbox packages/security/path_guard.py /opt/toolserver/packages/security/path_guard.py

COPY packages/sandbox/image/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

USER sandbox
WORKDIR /workspace

EXPOSE 8081

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
