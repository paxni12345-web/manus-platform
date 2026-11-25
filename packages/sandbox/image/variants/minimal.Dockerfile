# Manus Platform — Minimal Sandbox Image Variant (shell & file operations only)

FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apk add --no-cache bash ca-certificates curl git jq ripgrep tini && \
    addgroup -g 10001 -S sandbox && \
    adduser -u 10001 -S -G sandbox -h /home/sandbox -s /bin/bash sandbox && \
    mkdir -p /workspace /opt/toolserver && \
    chown -R sandbox:sandbox /workspace /opt/toolserver

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

USER sandbox
WORKDIR /workspace
EXPOSE 8081
ENTRYPOINT ["/sbin/tini", "--", "/usr/local/bin/entrypoint.sh"]
