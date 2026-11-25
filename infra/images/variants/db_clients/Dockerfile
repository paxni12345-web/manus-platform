# Sandbox variant image: db_clients
FROM debian:bookworm-slim

LABEL org.iris.variant="db_clients" org.iris.nonroot="true"
# pinned-dep: postgresql-client=15+248
# pinned-dep: default-mysql-client=1.1.0
# pinned-dep: sqlite3=3.40.1
# pinned-dep: redis-tools=5:7.0.15

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
