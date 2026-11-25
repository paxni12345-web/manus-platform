# Sandbox variant image: fullstack_js_py
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="fullstack_js_py" org.iris.nonroot="true"
# pinned-dep: nodejs=20.18.0
# pinned-dep: fastapi==0.115.2
# pinned-dep: uvicorn==0.32.0
# pinned-dep: pydantic==2.9.2

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
