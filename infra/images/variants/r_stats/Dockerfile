# Sandbox variant image: r_stats
FROM rocker/r-ver:4.4.1

LABEL org.iris.variant="r_stats" org.iris.nonroot="true"
# pinned-dep: r-base=4.4.1
# pinned-dep: tidyverse=2.0.0
# pinned-dep: data.table=1.16.2

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
