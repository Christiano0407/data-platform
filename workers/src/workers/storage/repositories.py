"""
workers/storage/repositories.py
  - Pattern Repository: toda query SQL vive aquí.
  - Los workers llaman métodos de negocio, nunca escriben SQL directamente.
  - ORM - SQL
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

# ---- ORM ----
from pydantic import json
from sqlalchemy import text
from sqlalchemy.orm import Session

from workers.core.logging import get_logger
from workers.pipeline.validators.schemas import CleanProductRow
from workers.utils.constants import (
   AUDIT_SCHEMA,
   BRANDS_TABLE,
   CATEGORIES_TABLE,
   DEFAULT_WAREHOUSE_CODE,
   IMAGES_TABLE,
   INVENTORY_TABLE,
   PIPELINE_RUNS_TABLE,
   PRODUCTS_TABLE,
   REJECTED_ROWS_TABLE,
   STAGING_TABLE,
)

log = get_logger(__name__)

# --------- Audit ORM ---------- #

class PipelineRunRepository:
   """CRUD sobre audit.pipeline_runs."""

   def __init__(self, session: Session) -> None:
      self._s = session

   def create(self, *, source_file: str, rows_read: int, worker_version: str) -> str:
      """Crea un nuevo run con estado 'running'. Retorna el UUID del run."""
      run_id = str(uuid.uuid4())
      self._s.execute(
         text(f"""
                 INSERT INTO {PIPELINE_RUNS_TABLE}
                    (id, source_file, rows_read, status, worker_version)
                VALUES
                    (:id, :src, :rows, 'running', :ver)
        """),  
        {"id": run_id, "src": source_file, "rows": rows_read, "ver": worker_version},
      )
      return run_id

   def complete(self, run_id: str, *, rows_inserted: int, rows_update: int, rows_rejected: int, duration_ms: int) -> None:
        """Marca el run (Actualización de la tabla) como exitoso con métricas finales."""
        self._s.execute(
            text(f"""
                    UPDATE {PIPELINE_RUNS_TABLE}
                        SET status        = 'success',
                            rows_inserted = :ins,
                            rows_updated  = :upd,
                            rows_rejected = :rej,
                            duration_ms   = :dur
                        WHERE id = :id
            """), 
          {
             "id": run_id, "ins": rows_inserted, "upd": rows_update, "rej": rows_rejected, "dur": duration_ms,
          },
        )

   def failed(self, run_id: str, *, error_message: str) -> None:
       """" Marca el run como fallido """
       self._s.execute(
           text(f"""
              UPDATE {PIPELINE_RUNS_TABLE}
              SET status = 'failed', error_message = :msg
              WHERE id = :id
             """),
             {
                 "id": run_id, "msg": error_message[:2000],
             }
       )

   def add_rejected_row(self, run_id: str, raw_data: dict, reason: str) -> None:
        """Registra una fila rechazada en audit.rejected_rows."""
        self._s.execute(
            text(f"""
                INSERT INTO {REJECTED_ROWS_TABLE} (batch_id, raw_data, rejection_reason)
                VALUES (:bid, :data::jsonb, :reason)
            """),
            {"bid": run_id, "data": json.dumps(raw_data, default=str), "reason": reason[:500]},
        )


# ── Staging Repository ────────────────────────────────────────
