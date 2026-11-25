# Sandbox variant image: rust_toolchain
FROM rust:1.82.0-slim-bookworm

LABEL org.iris.variant="rust_toolchain" org.iris.nonroot="true"
# pinned-dep: rustc=1.82.0
# pinned-dep: cargo=1.82.0
# pinned-dep: clippy=1.82.0

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
