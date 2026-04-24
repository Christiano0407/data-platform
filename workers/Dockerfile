# ============================================================
#  Dockerfile — ETL Workers
#  Build: docker build -t data-platform/workers .
#  Multiplatform: docker buildx build --platform linux/amd64,linux/arm64
# ============================================================

# ── Stage 1: uv binary ───────────────────────────────────────
FROM ghcr.io/astral-sh/uv:latest AS uv-bin

# ── Stage 2: Builder — instalar dependencias ─────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Copiar el binario de uv desde la stage anterior
COPY --from=uv-bin /uv /usr/local/bin/uv

# Instalar dependencias del sistema necesarias para compilar wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copiar primero el código fuente (necesario para el build editable)
COPY src/ ./src/

# Copiar archivos de dependencias DESPUÉS del código
COPY pyproject.toml uv.lock ./

# Crear venv y sincronizar dependencias con uv
RUN uv venv .venv && \
    uv sync --python .venv/bin/python && \
    uv pip install --python .venv/bin/python -e .

# ── Stage 3: Runtime ─────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Instalar solo libpq (runtime dependency de psycopg2)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Usuario no-root para seguridad (OWASP)
RUN groupadd --gid 1001 worker && \
    useradd --uid 1001 --gid worker --shell /bin/bash --create-home worker

WORKDIR /app

# Copiar el venv completo desde el builder
COPY --from=builder /build/.venv /app/.venv

# Copiar el código fuente
COPY --from=builder /build/src /app/src

USER worker

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src \
    PATH="/app/.venv/bin:$PATH"

CMD ["python", "-m", "workers.pipeline.orchestrator"]

# ── Metadata OCI ─────────────────────────────────────────────
LABEL org.opencontainers.image.title="data-platform-workers" \
      org.opencontainers.image.description="ETL pipeline: CSV → MinIO → PostgreSQL" \
      org.opencontainers.image.version="1.0.0"