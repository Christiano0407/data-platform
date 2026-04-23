"""
Process: ETL [Extract - Transform - Load]
workers/pipeline/workers/w1_ingest.py
  Worker 1 — Ingesta

    Responsabilidades:
      1. Validar que el CSV existe y tiene las columnas esperadas
      2. Subir el archivo original (sin modificar) a MinIO bucket raw/ [Archivo crudo]
      3. Cargar todas las filas como TEXT en raw.products_staging
      4. Crear el registro en audit.pipeline_runs con estado 'running'

    No transforma ni valida tipos — eso es W2.
"""

from __future__ import annotations
from pathlib import Path
from sqlalchemy.orm import Session
from workers.core.config import get_settings
from workers.core.logging import get_logger
from workers.storage import s3_minio
from workers.storage.repositories import PipelineRunRepository, StagingProducts, CatalogRepository
from workers.utils.constants import EXPECTED_CSV_COLUMNS
from workers.utils.exceptions import IngestionError
from workers.utils.helpers import format_s3_key

import pathlib as pd

logger = get_logger(__name__) # - History - Process -

def resolve_source_path(csv_path: str | Path | None) -> Path:
  """
    Determina el path final del CSV con el siguiente orden de prioridad:

      1. csv_path  (argumento explicito de la CLI o llamada programatica)
      2. settings.local_data_path  (LOCAL_DATA_PATH en .env)

    Raises IngestionError si ninguna fuente esta configurada.
  """
  settings = get_settings()

  if csv_path is not None:
    return Path(csv_path)

  env_path = settings.resolved_csv_path
  if env_path is not None:
    logger.info("w1.using_env_path", path=str(env_path))
    return env_path

  raise IngestionError(
    "No se especifico ruta de CSV. "
    "Pasa el Argumento en la CLI o configuration LOCAL_DATA_PATH en .env"
  )

def run(csv_path: str | Path | None , session: Session) -> tuple(str, str):
  """
    Ejecuta W1 completo.

    Args:
        csv_path: ruta local al CSV. Puede ser None si LOCAL_DATA_PATH
                  esta configurada en .env.
        session:  sesion SQLAlchemy activa (el orchestrator la provee).

    Returns:
        (batch_id, rows_read)
        batch_id  -- UUID del pipeline_run creado en audit.pipeline_runs
        rows_read -- numero de filas del CSV

    Raises:
        IngestionError: archivo no encontrado, CSV invalido, o fallo en S3.

    Quien llama a este metodo:
        orchestrator.run_pipeline()  ->  batch_id, rows = w1_ingest.run(csv_path, session)
        Luego pasa batch_id a w2_clean.run(batch_id, session).
  """
  setting = get_settings()

  # 1. Resolver path (CLI arg > .env > error)
  path = resolve_source_path(csv_path)

  if not path.exists():
    raise IngestionError(
      f"CSV no encontrado: {path} \n"
      f" Verifica LOCAL_DATA_PATH en tu .env o la ruta pasada en el CLI"
    )

  logger.info("w1.start", file=str(path), size_kb=round(path.stat().st_size / 1024, 1))

  # 2. Leer CSV (todo como string -- no castear aqui)
  try:
    df = pd.read_csv(
      path,
      dtype=str,
      encoding=setting.pipeline_csv_encoding,
      keep_default_na=False
    )
  except Exception as exc:
    raise IngestionError(f"Error leyendo csv `{path.name}`: {exc} ") from exc

  # Normalizar nombres de columnas
  df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(" ", "_", regex=False)
    )

  # 3. Validar columnas esperadas
  missing = EXPECTED_CSV_COLUMNS - set(df.columns)
  if missing:
    raise IngestionError(
      f"Columnas faltantes en `{path.name}`: {sorted(missing)} \n"
      f"Columnas encontradas: {sorted(df.columns.tolist())}"
    )

  rows_read = len(df)
  logger.info("w1.csv_loaded", rows=rows_read, columns=len(df.columns))

   # 4. Subir archivo original a MinIO (raw bucket)
    #    s3_object_key = "products/20240115_143022_data_api_v1.csv"
    #    El bucket (ej: "raw") y la key son argumentos separados de boto3
  s3_object_key = format_s3_key("products", path.name)

  try:
    s3_minio.ensure_bucket(setting.minio_bucket_raw)
    s3_minio.upload_file(path, setting.minio_bucket_raw, s3_object_key)
  except Exception as exc:
    raise IngestionError(f"Error Subiendo a MiniO Storage s3: {exc}") from exc

  # 5. Crear registro en audit.pipeline_runs (estado = 'running')
  run_repo = PipelineRunRepository(session)
  batch_id = run_repo.create(
    source_file=s3_object_key,
    rows_read=rows_read,
    worker_version=setting.worker_version,
  )

  # 6. Insertar filas en raw.products_staging (todo como TEXT)
  rows = df.where(df.notna(), other=None).to_dict(orient="records")
  staging_repo = CatalogRepository(session)
  staging_repo.bulk_insert(rows, batch_id)

  logger.info(
    "w1.done",
    batch_id=batch_id,
    rows_read=rows_read,
    s3_key=f"{setting.minio_bucket_raw}/{s3_object_key}"
  )
  return batch_id, rows_read