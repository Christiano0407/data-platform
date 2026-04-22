"""
workers/utils/constants.py
  - Constantes de negocio y del pipeline. | DB (Creamos)
  - Expresiones Regulares (ReGex)
  - Nunca hardcodear estos valores en la lógica — referenciar desde aquí.
"""

# ── CSV esperado ──────────────────────────────────────────────
EXPECTED_CSV_COLUMNS: frozenset[str] = frozenset({
    "id_producto",
    "nombre_producto",
    "descripcion_corta",
    "precio_usd",
    "categoria",
    "stock_disponible",
    "sku",
    "fecha_lanzamiento",
    "activo",
    "marca",
    "peso_kg",
    "dimensiones_cm",
    "valoracion_promedio",
    "num_valoraciones",
    "url_imagen",
})

# ── Patrones de validación ────────────────────────────────────
SKU_PATTERN: str = r"^[A-Z0-9\-]{3,64}$"
DIMENSIONS_PATTERN: str = r"^\d+(\.\d+)?[xX]\d+(\.\d+)?[xX]\d+(\.\d+)?$"

# ── S3 / MinIO rutas ──────────────────────────────────────────
S3_RAW_PREFIX: str = "products"           # raw/{prefix}/{timestamp}_{filename}
S3_PROCESSED_PREFIX: str = "products"    # processed/{prefix}/{batch_id}.parquet

# ── Warehouse defaults ────────────────────────────────────────
DEFAULT_WAREHOUSE_CODE: str = "MAIN"
DEFAULT_PRODUCT_ROLE: str = "reader"

# ── Audit ─────────────────────────────────────────────────────
AUDIT_SCHEMA: str = "audit"
RAW_SCHEMA: str = "raw"
WAREHOUSE_SCHEMA: str = "warehouse"

PIPELINE_RUNS_TABLE: str = f"{AUDIT_SCHEMA}.pipeline_runs"
REJECTED_ROWS_TABLE: str = f"{AUDIT_SCHEMA}.rejected_rows"
STAGING_TABLE: str = f"{RAW_SCHEMA}.products_staging"
PRODUCTS_TABLE: str = f"{WAREHOUSE_SCHEMA}.products"
INVENTORY_TABLE: str = f"{WAREHOUSE_SCHEMA}.inventory"
IMAGES_TABLE: str = f"{WAREHOUSE_SCHEMA}.product_images"
CATEGORIES_TABLE: str = f"{WAREHOUSE_SCHEMA}.categories"
BRANDS_TABLE: str = f"{WAREHOUSE_SCHEMA}.brands"
