# Sandbox variant image: python_data
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="python_data" org.iris.nonroot="true"
# pinned-dep: pandas==2.2.3
# pinned-dep: polars==1.9.0
# pinned-dep: duckdb==1.1.2
# pinned-dep: matplotlib==3.9.2

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
