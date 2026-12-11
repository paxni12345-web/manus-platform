FROM python:3.13-slim
# image ของ egress proxy
WORKDIR /app
USER nobody
ENV SERVICE_NAME=egress-proxy
