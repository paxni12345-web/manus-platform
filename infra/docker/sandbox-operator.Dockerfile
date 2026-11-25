FROM python:3.12-slim
# image ของ operator
WORKDIR /app
USER nobody
ENV SERVICE_NAME=sandbox-operator
