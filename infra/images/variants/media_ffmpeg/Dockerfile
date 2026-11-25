# Sandbox variant image: media_ffmpeg
FROM debian:bookworm-slim

LABEL org.iris.variant="media_ffmpeg" org.iris.nonroot="true"
# pinned-dep: ffmpeg=7:5.1.6-0
# pinned-dep: imagemagick=8:6.9.11
# pinned-dep: sox=14.4.2

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
