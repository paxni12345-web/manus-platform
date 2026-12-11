FROM python:3.13-slim
# image ของ apps/admin
WORKDIR /app
USER nobody
ENV SERVICE_NAME=admin
