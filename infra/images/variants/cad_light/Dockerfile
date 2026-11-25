# Sandbox variant image: cad_light
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="cad_light" org.iris.nonroot="true"
# pinned-dep: openscad=2021.01
# pinned-dep: ezdxf==1.3.4
# pinned-dep: trimesh==4.5.1

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
