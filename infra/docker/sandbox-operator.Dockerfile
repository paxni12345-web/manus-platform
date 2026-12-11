FROM python:3.13-slim
# image ของ operator
WORKDIR /app
USER nobody
ENV SERVICE_NAME=sandbox-operator
