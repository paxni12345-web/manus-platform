# Sandbox variant image: office_docs
FROM python:3.12.7-slim-bookworm

LABEL org.iris.variant="office_docs" org.iris.nonroot="true"
# pinned-dep: libreoffice-writer=4:24.2.5
# pinned-dep: python-docx==1.1.2
# pinned-dep: openpyxl==3.1.5
# pinned-dep: weasyprint==62.3

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/sh sandbox
WORKDIR /workspace
RUN chown sandbox:sandbox /workspace
USER sandbox
CMD ["sleep", "infinity"]
