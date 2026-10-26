FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY app/ /app/
RUN chmod +x /app/planner/bin/planner /app/public/check_public.py
WORKDIR /app
