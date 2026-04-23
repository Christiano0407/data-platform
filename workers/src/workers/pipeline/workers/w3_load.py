"""
workers/pipeline/workers/w3_load.py
Worker 3 — Carga [ETL(Load)]

  Responsabilidades:
    1. Upsert de categorías, marcas, productos, inventario e imágenes en PostgreSQL
    2. Exportar el dataset validado a MinIO/processed/ en formato Parquet
    3. Actualizar audit.pipeline_runs con métricas finales (done en orchestrator)

  Recibe CleanProductRow[] del W2 — ya validados y casteados.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import polars as pl
from sqlalchemy.orm import Session

from workers.core.config import get_settings
from workers.core.logging import get_logger
from workers.pipeline.validators.schemas import CleanProductRow
from workers.storage import s3_minio
from workers.storage.repositories import CatalogRepository
from workers.utils.helpers import format_s3_key, now_utc

log = get_logger(__name__)


@dataclass
class LoadResult:
  rows_inserted: int
  rows_update: int


def run(
    valid_rows: list[CleanProductRow],
    batch_id: str,
    source_file: str,
    session: Session,
    ) -> LoadResult:
  """
    Ejecuta W3 completo.

    - ETL [Load]

    Args:
        valid_rows:  filas ya limpias (output de W2).
        batch_id:    UUID del pipeline_run.
        source_file: s3_key del CSV original (para trazabilidad).
        session:     sesión SQLAlchemy activa.

    Returns:
        LoadResult con contadores de inserts y updates.
  """
  if not valid_rows:
    log.warning("w3.no_rows", batch_id=batch_id)
    return LoadResult(rows_inserted=0, rows_update=0)

  log.info("w3.start", batch_id=batch_id, rows=len(valid_rows))

  catalog_pipeline = CatalogRepository(session)
  rows_inserted = 0
  rows_update = 0

  # ── 1. Upsert fila por fila ───────────────────────────────
    # Usamos fila por fila para manejar ON CONFLICT correctamente por SKU.
    # Para volúmenes > 100k rows considerar COPY + merge en una sola query.
  for row in valid_rows:

    # Categoría (upsert → obtener ID)
    category_id = catalog_pipeline.update_category(row.category_name)

    # Marca (upsert → obtener ID, o None si no tiene marca)
    brand_id = catalog_pipeline.update_brand(row.brand_name) if row.brand_name else None

    # Producto
    product_id, was_inserted = catalog_pipeline.upsert_product (
      row,
      category_id = category_id,
      brand_id=brand_id,
      batch_id=batch_id,
      source_file=source_file
    )

    if was_inserted:
      rows_inserted += 1
    else:
      rows_update += 1

    # Inventario
    catalog_pipeline.upsert_inventory(product_id, row.stock_available)

    # Imagen Principal
    if row.url_imagen:
      catalog_pipeline.upsert_image(product_id, row.url_imagen)

  log.info(
        "w3.db_done",
        batch_id=batch_id,
        inserted=rows_inserted,
        updated=rows_update,
    )

  # ── 2. Exportar a MinIO/processed/ como Parquet ───────────
  _export_parquet(valid_rows, batch_id)

  return LoadResult(rows_inserted=rows_inserted, rows_updated=rows_update)


def _export_parquet(rows: list[CleanProductRow], batch_id: str) -> None:
  """
    - Serializa las filas válidas a Parquet y las sube a MinIO processed bucket.
    - El Parquet es el formato de salida para Databricks/analítica posterior.
  """
  settings = get_settings()

  # Convertir a dict para Polars (Pydantic → dict → Polars DataFrame)
  data = [r.model_dump() for r in rows]
  df = pl.DataFrame(data)

  # Polars no serializa Decimal directamente — convertir a float
  for col in df.columns:
    if df[col].dtype == pl.Decimal:
      df = df.with_columns(pl.col(col).cast(pl.Float64))

  s3_key = format_s3_key("products", f"{batch_id.parquet}")

  with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tmp:
    tmp_path = Path(tmp.name)

  try:
    df.write_parquet(tmp_path, compression="zstd")
    s3_minio.ensure_bucket(settings.minio_bucket_processed)
    s3_minio.upload_file(tmp_path, settings.minio_bucket_processed, s3_key)
    log.info(
      "w3.parquet_exported",
      bucket=settings.minio_bucket_processed,
      key=s3_key,
      rows=len(rows),
      size_bytes=tmp_path.stat().st_size,
    )
  finally:
    tmp_path.unlink(missing_ok=True)
