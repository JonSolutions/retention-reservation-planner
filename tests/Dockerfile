FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
RUN pip install pytest==8.4.1 pytest-json-ctrf==0.3.5
COPY . /tests/
RUN mkdir -p /app
RUN useradd -u 65532 -M -s /usr/sbin/nologin candidate \
    && mkdir -p /logs/verifier /tmp/candidate \
    && chmod 700 /tests \
    && chmod 755 /logs /logs/verifier \
    && chmod 1777 /tmp/candidate
WORKDIR /
