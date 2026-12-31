FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Utilidades mínimas de red: ping y tc (netem)
RUN apt-get update && \
    apt-get install -y --no-install-recommends iputils-ping iproute2 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app