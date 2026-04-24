"""
workers/pipeline/orchestrator.py
Orchestrator -- coordina W1 -> W2 -> W3

Es el unico punto de entrada al pipeline. Gestiona:
  - Resolver la ruta del CSV (CLI arg o LOCAL_DATA_PATH del .env)
  - La transaccion de base de datos que abarca los 3 workers
  - El logging de inicio y fin con metricas
  - El manejo de errores y rollback automatico

Uso programatico:
    from workers.pipeline.orchestrator import run_pipeline
    run_pipeline("/mnt/c/Chris/Documents/data_api_v1.csv")
    run_pipeline()   # usa LOCAL_DATA_PATH del .env

Uso desde CLI:
    uv run run-pipeline /mnt/c/Chris/Documents/data_api_v1.csv
    uv run run-pipeline                                           # usa .env  # noqa: W293
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from sqlalchemy import text

from workers.core.config import get_settings
from workers.core.database import get_session, test_check_connection
from workers.core.logging import get_logger, setup_logging
from workers.pipeline.workers import w1_ingest, w2_clean, w3_load
from workers.storage.repositories import PipelineRunRepository
from workers.utils.exceptions import PipelineError

log = get_logger(__name__)

def run_pipeline(csv_path: str | Path | None = None) -> None:
  """
    Ejecuta el pipeline completo: W1 -> W2 -> W3.

    - DB & Minio Storage s3

    Flujo de ejecucion:
    ┌─────────────────────────────────────────────────────┐
    │  orchestrator.run_pipeline(csv_path)                │
    │                                                     │
    │  session = get_session()  <- una sola transaccion  │
    │     │                                               │
    │     ├── W1: w1_ingest.run(csv_path, session)       │
    │     │       CSV -> MinIO raw/ + staging             │
    │     │       retorna: (batch_id, rows_read)          │
    │     │                                               │
    │     ├── W2: w2_clean.run(batch_id, session)        │
    │     │       staging -> validacion Pydantic          │
    │     │       retorna: CleanResult(valid, rejected)   │
    │     │                                               │
    │     └── W3: w3_load.run(valid, batch_id, session)  │
    │             valid -> upsert PostgreSQL              │
    │             valid -> Parquet en MinIO processed/    │
    │             retorna: LoadResult(inserted, updated)  │
    │                                                     │
    │  commit() si todo OK -- rollback() si cualquier    │
    │  worker falla                                       │
    └─────────────────────────────────────────────────────┘

    Args:
        csv_path: ruta al CSV. Si es None, usa LOCAL_DATA_PATH del .env.

    Raises:
        PipelineError: si algun worker falla.
  """

  start_time = time.perf_counter()
  settings = get_settings()

  log.info(
    "pipeline.start",
    file=str(csv_path) if csv_path else settings.local_data_path or "env",
    env=settings.environment,
    version=settings.worker_version,
    data_source=settings.data_source,
  )

  # === Verificar conectividad antes de arrancar ===
  if not test_check_connection():
    raise PipelineError("No se puede conectar a Postgres - Minio. Abortando...")

  batch_id:str | None = None

  with get_session() as session:
    run_repo = PipelineRunRepository(session)

    try:
      # W1: Ingesta
      # csv_path puede ser None -> w1 lo resuelve desde .env
      batch_id, rows_read = w1_ingest.run(csv_path, session)

      # W2: Limpieza y normalizacion
      # recibe batch_id para leer de staging, retorna valid + rejected
      clean_result = w2_clean.run(batch_id, session)

      # W3: Carga en PostgreSQL + export Parquet
      # leer source_file del run para trazabilidad en el log de W3
      source_row = session.execute(
        text(
          "SELECT source_file FROM audit.pipeline_runs WHERE id = :id"
        ),
        { "id": batch_id },
      ).fetchone()

      source_file = source_row.source_file if source_row else str(csv_path or "")

      load_result = w3_load.run(
        valid_rows=clean_result.valid,
        batch_id=batch_id,
        source_file=source_file,
        session=session,
      )

      # Cerrar el run con metricas finales
      duration_ms = int((time.perf_counter() - start_time) * 1000)

      run_repo.complete(
        run_id=batch_id,
        rows_inserted=load_result.rows_inserted,
        rows_update=load_result.rows_update,
        rows_rejected=len(clean_result.reject),
        duration_ms= duration_ms
      )

      log.info(
        "pipeline.done",
        batch_id=batch_id,
        duration_ms=duration_ms,
        rows_read=rows_read,
        rows_inserted=load_result.rows_inserted,
        rows_updated=load_result.rows_update,
        rows_rejected=len(clean_result.reject),
      )

    except Exception as exc:
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        log.exception(
            "pipeline.failed",
            batch_id=batch_id,
            duration_ms=duration_ms,
            error=str(exc),
        )
        if batch_id:
            try:
                run_repo.fail(run_id=batch_id, error_message=str(exc))
            except Exception:
                pass
        if not isinstance(exc, PipelineError):
            raise PipelineError(f"Error inesperado: {exc}") from exc
        raise



def main() -> None:
    """
    Entry point CLI registrado en pyproject.toml como 'run-pipeline'.

    Ejemplos:
        uv run run-pipeline                                       <- usa .env
        uv run run-pipeline /mnt/c/Chris/Documents/data.csv      <- ruta explicita
    """
    setup_logging()
    args = sys.argv[1:]

    # Filtrar flags y obtener el path si se paso
    csv_arg = next((a for a in args if not a.startswith("--")), None)
    csv_path = Path(csv_arg) if csv_arg else None

    try:
        run_pipeline(csv_path)
    except PipelineError as exc:
        log.error("pipeline.aborted", reason=str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
