# Sandbox variant image: dotnet_sdk
FROM mcr.microsoft.com/dotnet/sdk:8.0.403-bookworm-slim

LABEL org.iris.variant="dotnet_sdk" org.iris.nonroot="true"
# pinned-dep: dotnet-sdk=8.0.403

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
