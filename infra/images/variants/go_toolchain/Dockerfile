# Sandbox variant image: go_toolchain
FROM golang:1.23.2-bookworm

LABEL org.iris.variant="go_toolchain" org.iris.nonroot="true"
# pinned-dep: golang=1.23.2
# pinned-dep: golangci-lint=1.61.0

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
