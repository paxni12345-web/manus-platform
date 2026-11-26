# Sandboxed Android Emulator image (KVM + adb + headless emulator)
FROM ubuntu:24.04

LABEL org.iris.variant="android-emu" org.iris.nonroot="true"

ENV DEBIAN_FRONTEND=noninteractive \
    ANDROID_HOME=/opt/android-sdk \
    ANDROID_SDK_ROOT=/opt/android-sdk \
    ANDROID_AVD_HOME=/home/sandbox/.android/avd \
    PATH="/opt/android-sdk/cmdline-tools/latest/bin:/opt/android-sdk/platform-tools:/opt/android-sdk/emulator:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    adb \
    ca-certificates \
    curl \
    libgl1 \
    libnss3 \
    libpulse0 \
    libx11-6 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxi6 \
    libxrandr2 \
    libxtst6 \
    openjdk-17-jre-headless \
    qemu-kvm \
    unzip \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/bash sandbox \
    && mkdir -p /opt/android-sdk /home/sandbox/.android/avd /workspace \
    && chown -R sandbox:sandbox /opt/android-sdk /home/sandbox/.android /workspace

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

WORKDIR /workspace
USER sandbox

EXPOSE 5554 5555

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
