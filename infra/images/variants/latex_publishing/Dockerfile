# Sandbox variant image: latex_publishing
FROM debian:bookworm-slim

LABEL org.iris.variant="latex_publishing" org.iris.nonroot="true"
# pinned-dep: texlive-xetex=2022.20230122
# pinned-dep: texlive-lang-other=2022.20230122
# pinned-dep: fonts-thsarabunnew=0.1

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
