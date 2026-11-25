# Sandbox variant image: minimal_shell
FROM alpine:3.20.3

LABEL org.iris.variant="minimal_shell" org.iris.nonroot="true"
# pinned-dep: bash=5.2.26-r0
# pinned-dep: curl=8.10.1-r0
# pinned-dep: jq=1.7.1-r0
# pinned-dep: ca-certificates=20240705-r0

RUN addgroup -S sandbox && adduser -S -G sandbox sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
