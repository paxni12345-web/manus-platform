# Sandbox variant image: geo_gdal
FROM ghcr.io/osgeo/gdal:ubuntu-small-3.9.2

LABEL org.iris.variant="geo_gdal" org.iris.nonroot="true"
# pinned-dep: gdal=3.9.2
# pinned-dep: shapely==2.0.6
# pinned-dep: pyproj==3.7.0

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
