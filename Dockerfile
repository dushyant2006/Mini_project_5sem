FROM node:22-bookworm-slim AS frontend-build

WORKDIR /build

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PIP_NO_CACHE_DIR=1
ENV CODEDRIFT_PUBLIC_DEMO=1
ENV CODEDRIFT_LOCAL_AI=0
ENV CODEDRIFT_ENABLE_LOCAL_NPM=0
ENV CODEDRIFT_CACHE_ENABLED=0
ENV CODEDRIFT_SCAN_DIR=/data/scans
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1
ENV MKL_NUM_THREADS=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY data/ ./data/

RUN pip install .

COPY --from=frontend-build /build/dist ./frontend/dist

RUN useradd --create-home --uid 10001 codedrift \
    && mkdir -p /data/scans \
    && chown -R codedrift:codedrift /data

USER codedrift

EXPOSE 8000

CMD ["sh", "-c", "python -m uvicorn codedrift.api.production:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers --no-access-log"]

ENV PYTHONPATH=/app/src
