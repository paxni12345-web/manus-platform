# Sandbox variant image: security_scanners
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="security_scanners" org.iris.nonroot="true"
# pinned-dep: ruff==0.7.1
# pinned-dep: bandit==1.7.10
# pinned-dep: semgrep==1.92.0
# pinned-dep: pip-audit==2.7.3

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
