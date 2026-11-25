# Sandbox variant image: node_web
FROM node:20.18.0-bookworm-slim

LABEL org.iris.variant="node_web" org.iris.nonroot="true"
# pinned-dep: typescript@5.6.3
# pinned-dep: pnpm@9.12.2
# pinned-dep: vitest@2.1.3

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
