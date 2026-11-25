FROM python:3.12-slim
# image ของ egress proxy
WORKDIR /app
USER nobody
ENV SERVICE_NAME=egress-proxy
