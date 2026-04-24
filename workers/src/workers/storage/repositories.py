"""
workers/storage/repositories.py
  - Pattern Repository: toda query SQL vive aquí.
  - Los workers llaman métodos de negocio, nunca escriben SQL directamente.
  - ORM - SQL
  -  Upsert (Insert OR Update):
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import json as pydantic_json
from sqlalchemy import text
from sqlalchemy.orm import Session

from workers.core.logging import get_logger
from workers.pipeline.validators.schemas import CleanProductRow
from workers.utils.constants import (
    DEFAULT_WAREHOUSE_CODE,
    IMAGES_TABLE,
    INVENTORY_TABLE,
    PRODUCTS_TABLE,
    STAGING_TABLE,
)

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



# ── Catalog Repository ────────────────────────────────────────

class CatalogRepository:
    """
        - Upserts de categorías, marcas, productos, inventario e imágenes.
        - Todos los métodos son idempotentes (ON CONFLICT DO UPDATE).
    """

    def __init__(self, session: Session) -> None:
        self._s = session

    def bulk_insert(self, rows: list[dict], batch_id: str) -> int:
        """
        Inserta filas en raw.products_staging (staging table).
        Recibe rows como dict con keys = nombres de columnas.
        """
        if not rows:
            return 0
        
        columns = list(rows[0].keys())
        col_names = ", ".join(columns)
        placeholders = ", ".join([f":{col}" for col in columns])
        
        for row in rows:
            row["batch_id"] = batch_id
        
        col_names += ", batch_id"
        placeholders += ", :batch_id"
        
        self._s.execute(
            text(f"""
                INSERT INTO {STAGING_TABLE} ({col_names})
                VALUES ({placeholders})
            """),
            rows
        )
        self._s.commit()
        return len(rows)

    def fetch_by_batch(self, batch_id: str) -> list[dict]:
        """Lee todas las filas de staging para un batch_id."""
        result = self._s.execute(
            text(f"""
                SELECT * FROM {STAGING_TABLE}
                WHERE batch_id = :batch_id
            """),
            {"batch_id": batch_id}
        )
        return [dict(row._mapping) for row in result]

    def update_category(self, name: str) -> int:
         """Inserta o retorna la categoría existente. Retorna el ID."""
         result = self._s.execute(
             text("""
                INSERT INTO {CATEGORIES_TABLE} (name)
                  VALUES(:name)
                  ON CONFLICT (name) DO UPDATE SET name = EXCLUDE.name
                  RETURN id
             """),
             {  "name": name },
         )
         return result.scalar_one()

    def update_brand(self, name:str) -> int:
         """Inserta o retorna la marca existente. Retorna el ID."""
         result = self._s.execute(
             text("""
                INSERT INTO {BRANDS_TABLE} (name)
                VALUES(:name)
                ON CONFLICT (name) DO UPDATE SET name = EXCLUDE.name
                RETURN id
                """),
                { "name", name },
         )
         return result.scalar_one()

    def upsert_product(
        self,
        row: CleanProductRow,
        *,
        category_id: int,
        brand_id: int | None,
        batch_id: str,
        source_file: str,
    ) -> tuple[str, bool]:
        """
        Upsert por SKU. Retorna (product_uuid, was_inserted).
        was_inserted=True → INSERT, False → UPDATE.
        """
        result = self._s.execute(
            text(f"""
                INSERT INTO {PRODUCTS_TABLE} (
                    sku, name, short_description, price_usd,
                    category_id, brand_id, weight_kg, dimensions_cm,
                    launch_date, active, avg_rating, num_ratings,
                    source_file, batch_id
                ) VALUES (
                    :sku, :name, :short_desc, :price,
                    :cat_id, :brand_id, :weight, :dims,
                    :launch, :active, :avg_rating, :num_ratings,
                    :src, :batch_id
                )
                ON CONFLICT (sku) DO UPDATE SET
                    name              = EXCLUDED.name,
                    short_description = EXCLUDED.short_description,
                    price_usd         = EXCLUDED.price_usd,
                    category_id       = EXCLUDED.category_id,
                    brand_id          = EXCLUDED.brand_id,
                    weight_kg         = EXCLUDED.weight_kg,
                    dimensions_cm     = EXCLUDED.dimensions_cm,
                    launch_date       = EXCLUDED.launch_date,
                    active            = EXCLUDED.active,
                    avg_rating        = EXCLUDED.avg_rating,
                    num_ratings       = EXCLUDED.num_ratings,
                    batch_id          = EXCLUDED.batch_id,
                    updated_at        = now()
                RETURNING id, (xmax = 0) AS inserted
            """),
            {
                "sku": row.sku,
                "name": row.name,
                "short_desc": row.short_description,
                "price": row.price_usd,
                "cat_id": category_id,
                "brand_id": brand_id,
                "weight": row.weight_kg,
                "dims": row.dimensions_cm,
                "launch": row.launch_date,
                "active": row.active,
                "avg_rating": row.avg_rating,
                "num_ratings": row.num_ratings,
                "src": source_file,
                "batch_id": batch_id,
            },
        )
        record = result.fetchone()
        return str(record.id), bool(record.inserted)

    def upsert_inventory(self, product_id: str, stock: int) -> None:
        """Upsert de stock para el almacén principal."""
        self._s.execute(
            text(f"""
                INSERT INTO {INVENTORY_TABLE} (product_id, warehouse_code, stock_available)
                VALUES (:pid, :wh, :stock)
                ON CONFLICT (product_id, warehouse_code) DO UPDATE
                SET stock_available = EXCLUDED.stock_available,
                    updated_at      = now()
            """),
            {"pid": product_id, "wh": DEFAULT_WAREHOUSE_CODE, "stock": stock},
        )

    def upsert_image(self, product_id: str, url: str) -> None:
        """Inserta imagen principal si no existe ya una."""
        self._s.execute(
            text(f"""
                INSERT INTO {IMAGES_TABLE} (product_id, url, is_primary)
                VALUES (:pid, :url, TRUE)
                ON CONFLICT DO NOTHING
            """),
            {"pid": product_id, "url": url},
        )
