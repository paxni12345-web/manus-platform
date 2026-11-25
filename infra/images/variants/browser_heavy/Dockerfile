# Sandbox variant image: browser_heavy
FROM mcr.microsoft.com/playwright/python:v1.48.0-noble

LABEL org.iris.variant="browser_heavy" org.iris.nonroot="true"
# pinned-dep: playwright==1.48.0
# pinned-dep: beautifulsoup4==4.12.3
# pinned-dep: lxml==5.3.0

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
