# ============================================================
#  Dockerfile — ETL Workers
#  Build: docker build -t data-platform/workers .
#  Multiplatform: docker buildx build --platform linux/amd64,linux/arm64
# ============================================================

# ── Stage 1: uv binary ───────────────────────────────────────
# Copiamos solo el binario de uv desde su imagen oficial.
# Esto es más limpio que "pip install uv" y no contamina el entorno base.
FROM ghcr.io/astral-sh/uv:latest AS uv-bin

# ── Stage 2: Builder — instalar dependencias ─────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Copiar el binario de uv desde la stage anterior
COPY --from=uv-bin /uv /usr/local/bin/uv

# Instalar dependencias del sistema necesarias para compilar wheels
# (psycopg2-binary las necesita en algunas plataformas)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# PRIMERO: solo los archivos de dependencias
# Esto permite que Docker reutilice el caché de esta layer
# mientras el código fuente no cambie (cambio frecuente ≠ invalidar deps)
COPY pyproject.toml uv.lock ./

# uv sync con --system instala directamente en el Python del contenedor
# sin crear un virtualenv interno (.venv/)
# --frozen garantiza reproducibilidad exacta del uv.lock
# --no-dev excluye pytest, ruff, mypy — no necesarios en producción
RUN uv sync \
    --frozen \
    --no-dev \
    --system

# SEGUNDO: copiar el código fuente (se invalida el caché solo si el código cambia)
COPY src/ ./src/

# Instalar el paquete propio en modo editable en el Python del sistema
RUN uv pip install --system --no-deps -e .

# ── Stage 3: Runtime ─────────────────────────────────────────
# Usar la misma base slim limpia — sin las herramientas de build
FROM python:3.12-slim AS runtime

# Instalar solo libpq (runtime dependency de psycopg2) — sin build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Usuario no-root para seguridad (OWASP)
RUN groupadd --gid 1001 worker && \
    useradd --uid 1001 --gid worker --shell /bin/bash --create-home worker

WORKDIR /app

# Copiar solo lo instalado desde el builder (sin herramientas de build)
COPY --from=builder --chown=worker:worker /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder --chown=worker:worker /usr/local/bin /usr/local/bin
COPY --from=builder --chown=worker:worker /build/src ./src

USER worker

# Variables de entorno — el código las lee desde .env o variables del contenedor
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src

# Entry point: usa el script instalado por pyproject.toml [project.scripts]
# Equivalente a: python -m workers.pipeline.orchestrator
# Se puede sobreescribir con: docker run ... python scripts/seed_minio.py
CMD ["run-pipeline"]

# ── Metadata OCI ─────────────────────────────────────────────
LABEL org.opencontainers.image.title="data-platform-workers" \
      org.opencontainers.image.description="ETL pipeline: CSV → MinIO → PostgreSQL" \
      org.opencontainers.image.version="1.0.0"