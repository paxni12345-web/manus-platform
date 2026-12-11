FROM python:3.13-slim
# image เว็บเอกสาร
WORKDIR /app
USER nobody
ENV SERVICE_NAME=docs-site
