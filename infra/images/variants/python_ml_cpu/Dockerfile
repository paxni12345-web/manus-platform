# Sandbox variant image: python_ml_cpu
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="python_ml_cpu" org.iris.nonroot="true"
# pinned-dep: numpy==2.1.2
# pinned-dep: scipy==1.14.1
# pinned-dep: scikit-learn==1.5.2
# pinned-dep: torch==2.5.0+cpu

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
