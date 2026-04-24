"""
workers/pipeline/workers/w2_clean.py
Worker 2 — Limpieza y Normalización | Validación de datos & tipos

  Responsabilidades:
    1. Leer filas de raw.products_staging para el batch_id dado
    2. Castear y validar cada fila con Pydantic (RawProductRow → CleanProductRow)
    3. Aplicar reglas de negocio (rules.py)
    4. Separar en valid_rows y rejected_rows
    5. Registrar los rechazos en audit.rejected_rows

  - ORM con sqlalchemy
  - Usa Polars para el procesamiento en memoria (más rápido que pandas para
    operaciones de transformación sobre DataFrames grandes).
"""
from __future__ import annotations

from dataclasses import dataclass

import polars as pl
from pydantic import ValidationError
from sqlalchemy.orm import Session

from workers.core.logging import get_logger
from workers.pipeline.validators.rules import run_all_rules
from workers.pipeline.validators.schemas import CleanProductRow, RawProductRow
from workers.storage.repositories import PipelineRunRepository, StagingProducts, CatalogRepository


# ---- Logs (history) ----
log = get_logger(__name__)

@dataclass
class CleanResult:
  valid: list[CleanProductRow]
  reject: list[dict] # {"raw_data": dict, "reason": str}


# = Run w1(batch id) & DB - ORM =
def run(batch_id: str, session: Session) -> CleanResult:
  """
    Ejecuta W2 completo para un batch_id (w1 / Unique ID -uuid) dado.

    Args:
        batch_id: UUID del pipeline_run (creado por W1).
        session:  sesión SQLAlchemy activa.

    Returns:
        CleanResult con listas de filas válidas y rechazadas.
    """
  log.info("w2.start", batch_id=batch_id)

  # ── 1. Leer del staging (Catalog Products) ───────────────────────────────────
  staging_repo = CatalogRepository(session)
  raw_rows = staging_repo.fetch_by_batch(batch_id) # ID Unique / UUID

  if not raw_rows:
    log.warning("w2.empty_staying", batch_id=batch_id)
    return CleanResult(valid=[], reject=[])

   # ── 2. Convertir a Polars para procesamiento vectorizado ──
    # Usamos Polars solo para operaciones de columna (strip, lowercase, etc.)
    # La validación fila a fila la hace Pydantic — no Polars
  df= pl.DataFrame(raw_rows)

  # Strip de espacios en columnas de texto masivamente
  str_col = [col for col, dtype in zip(df.columns, df.dtypes) if dtype == pl.Utf8]
  df = df.with_columns([
    pl.col(c).str.strip_chars() for c in str_col
  ])

  # ── 3. Validar y castear fila por fila ────────────────────
  valid: list[CleanProductRow] = []
  rejected: list[dict] = []
  run_repo = PipelineRunRepository(session)

  # Convertir Polars DataFrame a lista de dicts correctamente
  dict_list = df.to_dicts()

  for row_dict in dict_list:
    raw_data = {
      k: v for k, v in row_dict.items() if k not in ("id", "batch_id", "loaded_at")
    }

    # Paso A: construir RawProductRow (mapeo de columnas)
    try:
      raw_row = RawProductRow(**raw_data)
    except Exception as exc:
      reason = f"Error mapeado/encontrado en Columnas(Columns): {exc}"
      rejected.append({"raw_data": raw_data, "reason": reason})
      run_repo.add_rejected_row(batch_id, raw_data, reason)
      continue

    # Paso B: validar y castear con Pydantic (Tipar Datos)
    try:
      clean_row = CleanProductRow.from_raw(raw_row)
    except (ValidationError, ValueError) as exc:
      reason = str(exc)[:500]
      rejected.append({
        "raw_data": raw_data, "reason": reason
      })
      run_repo.add_rejected_row(batch_id, raw_data, reason)
      continue

    # Paso C: reglas de negocio adicionales
    business_issues = run_all_rules(clean_row)
    if business_issues:
      reason = "; ".join(str(i) for i in business_issues)
      rejected.append({ "raw_data": raw_data, "reason": reason })
      run_repo.add_rejected_row(batch_id, raw_data, reason)
      continue

    valid.append(clean_row)

  pct_valid = round(len(valid) / len(raw_rows) * 100, 1) if raw_rows else 0

  log.info(
    "w2.done",
    batch_id = batch_id,
    total=len(raw_rows),
    valid=len(valid),
    rejected=len(rejected),
    pct_valid=pct_valid,
  )

  return CleanResult(valid=valid, reject=rejected)