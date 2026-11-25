FROM python:3.12-slim
# image เว็บเอกสาร
WORKDIR /app
USER nobody
ENV SERVICE_NAME=docs-site
