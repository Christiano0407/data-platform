"""
workers/storage/repositories.py
  - Pattern Repository: toda query SQL vive aquí.
  - Los workers llaman métodos de negocio, nunca escriben SQL directamente.
  - ORM - SQL
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import json as pydantic_json
from sqlalchemy import text
from sqlalchemy.orm import Session

from workers.core.logging import get_logger

log = get_logger(__name__)


class PipelineRunRepository:
    """CRUD sobre audit.pipeline_runs."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def create(
        self,
        *,
        source_file: str,
        rows_read: int,
        worker_version: str,
    ) -> str:
        """Crea un nuevo run con estado 'running'. Retorna el UUID del run."""
        run_id = str(uuid.uuid4())
        self._s.execute(
            text(
                """
                INSERT INTO audit.pipeline_runs
                    (id, source_file, rows_read, status, worker_version)
                VALUES
                    (:id, :src, :rows, 'running', :ver)
                """
            ),
            {
                "id": run_id,
                "src": source_file,
                "rows": rows_read,
                "ver": worker_version,
            },
        )
        return run_id

    def complete(
        self,
        run_id: str,
        *,
        rows_inserted: int,
        rows_updated: int,
        rows_rejected: int,
        duration_ms: int,
    ) -> None:
        """Marca el run como exitoso con métricas finales."""
        self._s.execute(
            text(
                """
                UPDATE audit.pipeline_runs
                SET status = 'success',
                    rows_inserted = :ins,
                    rows_updated = :upd,
                    rows_rejected = :rej,
                    duration_ms = :dur
                WHERE id = :id
                """
            ),
            {
                "id": run_id,
                "ins": rows_inserted,
                "upd": rows_updated,
                "rej": rows_rejected,
                "dur": duration_ms,
            },
        )

    def failed(self, run_id: str, *, error_message: str) -> None:
        """Marca el run como fallido."""
        self._s.execute(
            text(
                """
                UPDATE audit.pipeline_runs
                SET status = 'failed', error_message = :msg
                WHERE id = :id
                """
            ),
            {"id": run_id, "msg": error_message[:2000]},
        )

    def add_rejected_row(
        self,
        run_id: str,
        raw_data: dict[str, Any],
        reason: str,
    ) -> None:
        """Registra una fila rechazada en audit.rejected_rows."""
        self._s.execute(
            text(
                """
                INSERT INTO audit.rejected_rows
                    (batch_id, raw_data, rejection_reason)
                VALUES (:bid, :data::jsonb, :reason)
                """
            ),
            {
                "bid": run_id,
                "data": pydantic_json.dumps(raw_data, default=str),
                "reason": reason[:500],
            },
        )


# ── Staging Repository ────────────────────────────────────────
class StagingProducts:
    """Escritura y lectura de raw.products_staging"""

    def __init__(self, session: Session) -> None:
        self._s = session
  
    def build_insert(self, rows: list[dict], batch_id: str) -> int:
        """
          Inserta filas en staging. Retorna el número de filas insertadas.
          Todas las columnas son TEXT — el staging no valida tipos.
        """
        if not rows:
            return 0

        for row in rows:
            row["batch_id"] = batch_id

        self._s.execute(
            text(
              """
                INSERT INTO {STAGING_TABLE} (
                    batch_id, id_producto, nombre_producto, descripcion_corta,
                    precio_usd, categoria, stock_disponible, sku,
                    fecha_lanzamiento, activo, marca, peso_kg, dimensiones_cm,
                    valoracion_promedio, num_valoraciones, url_imagen
                ) VALUES (
                    :batch_id, :id_producto, :nombre_producto, :descripcion_corta,
                    :precio_usd, :categoria, :stock_disponible, :sku,
                    :fecha_lanzamiento, :activo, :marca, :peso_kg, :dimensiones_cm,
                    :valoracion_promedio, :num_valoraciones, :url_imagen
                )
              """
            ),
            rows,
        )
        return len(rows)
    
    def fetcH_by_batch(self, batch_id: str) -> list[dict]:
        """Lee todas las filas de un batch del staging."""
        result = self._s.execute(
            text(
                """
                  SELECT * FROM {STAYING_TABLE} WHERE batch_id = :batch_id
                """
            ),
            { "batch_id": batch_id }
        )
        return [dict(row._mapping) for row in result]