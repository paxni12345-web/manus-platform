# Sandbox variant image: ocr_thai
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="ocr_thai" org.iris.nonroot="true"
# pinned-dep: tesseract-ocr-tha=4.1.0
# pinned-dep: tesseract-ocr=5.3.0
# pinned-dep: fonts-thsarabunnew=0.1
# pinned-dep: pillow==10.4.0

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
