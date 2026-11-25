# Sandbox variant image: java_jdk21
FROM eclipse-temurin:21.0.5_11-jdk-jammy

LABEL org.iris.variant="java_jdk21" org.iris.nonroot="true"
# pinned-dep: maven=3.8.7
# pinned-dep: gradle=8.10.2

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
