-- ============================================================
-- init.sql — Data Platform
-- Database: data-travel-db
-- Usuario: travel
-- ============================================================

-- ── Schemas ───────────────────────────────────────────────────
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS warehouse;
CREATE SCHEMA IF NOT EXISTS staging;

-- ── Audit Schema ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit.pipeline_runs (
    id              UUID PRIMARY KEY,
    source_file     TEXT NOT NULL,
    rows_read       INTEGER NOT NULL DEFAULT 0,
    rows_inserted   INTEGER DEFAULT NULL,
    rows_update     INTEGER DEFAULT NULL,
    rows_rejected   INTEGER DEFAULT NULL,
    status          TEXT NOT NULL DEFAULT 'running'
                    CHECK (status IN ('running', 'success', 'failed')),
    worker_version  TEXT,
    error_message   TEXT,
    duration_ms     INTEGER,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_status ON audit.pipeline_runs(status);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_created ON audit.pipeline_runs(created_at DESC);

CREATE TABLE IF NOT EXISTS audit.rejected_rows (
    id              SERIAL PRIMARY KEY,
    batch_id        UUID NOT NULL REFERENCES audit.pipeline_runs(id) ON DELETE CASCADE,
    raw_data        JSONB NOT NULL,
    rejection_reason TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rejected_rows_batch ON audit.rejected_rows(batch_id);

-- ── Raw Schema ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS raw.products_staging (
    id                  SERIAL PRIMARY KEY,
    batch_id            UUID NOT NULL REFERENCES audit.pipeline_runs(id) ON DELETE CASCADE,
    id_producto         TEXT,
    nombre_producto     TEXT,
    descripcion_corta   TEXT,
    precio_usd          TEXT,
    categoria           TEXT,
    stock_disponible    TEXT,
    sku                 TEXT,
    fecha_lanzamiento   TEXT,
    activo              TEXT,
    marca               TEXT,
    peso_kg             TEXT,
    dimensiones_cm      TEXT,
    valoracion_promedio TEXT,
    num_valoraciones    TEXT,
    url_imagen          TEXT,
    loaded_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_staging_batch ON raw.products_staging(batch_id);

-- ── Warehouse Schema ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS warehouse.categories (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    slug        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_categories_name ON warehouse.categories(name);

CREATE TABLE IF NOT EXISTS warehouse.brands (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    slug        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_brands_name ON warehouse.brands(name);

CREATE TABLE IF NOT EXISTS warehouse.products (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sku                 TEXT NOT NULL UNIQUE,
    name                TEXT NOT NULL,
    short_description  TEXT,
    price_usd           NUMERIC(10,2) NOT NULL CHECK (price_usd >= 0 AND price_usd <= 999999),
    category_id         INTEGER REFERENCES warehouse.categories(id),
    brand_id            INTEGER REFERENCES warehouse.brands(id),
    weight_kg           NUMERIC(8,3),
    dimensions_cm       TEXT,
    launch_date         DATE,
    active              BOOLEAN NOT NULL DEFAULT TRUE,
    avg_rating          NUMERIC(3,2) CHECK (avg_rating >= 0 AND avg_rating <= 5),
    num_ratings         INTEGER NOT NULL DEFAULT 0 CHECK (num_ratings >= 0),
    source_file         TEXT,
    batch_id            UUID REFERENCES audit.pipeline_runs(id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_products_sku ON warehouse.products(sku);
CREATE INDEX IF NOT EXISTS idx_products_category ON warehouse.products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_created ON warehouse.products(created_at DESC);

CREATE TABLE IF NOT EXISTS warehouse.inventory (
    id                SERIAL PRIMARY KEY,
    product_id        UUID NOT NULL UNIQUE REFERENCES warehouse.products(id) ON DELETE CASCADE,
    warehouse_code    TEXT NOT NULL DEFAULT 'MAIN',
    stock_available   INTEGER NOT NULL DEFAULT 0 CHECK (stock_available >= 0),
    reserved          INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (product_id, warehouse_code)
);

CREATE INDEX IF NOT EXISTS idx_inventory_warehouse ON warehouse.inventory(warehouse_code);

CREATE TABLE IF NOT EXISTS warehouse.product_images (
    id          SERIAL PRIMARY KEY,
    product_id  UUID NOT NULL REFERENCES warehouse.products(id) ON DELETE CASCADE,
    url         TEXT NOT NULL,
    alt_text    TEXT,
    is_primary  BOOLEAN NOT NULL DEFAULT FALSE,
    position    INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (product_id, url)
);

CREATE INDEX IF NOT EXISTS idx_images_product ON warehouse.product_images(product_id);

-- ── Comments ──────────────────────────────────────────────────
COMMENT ON TABLE audit.pipeline_runs     IS 'Auditoría de ejecuciones del pipeline ETL';
COMMENT ON TABLE audit.rejected_rows    IS 'Filas del CSV rechazadas durante W2 con razón';
COMMENT ON TABLE raw.products_staging   IS 'Staging: datos crudos del CSV antes de limpieza';
COMMENT ON TABLE warehouse.categories    IS 'Catálogo de categorías de productos';
COMMENT ON TABLE warehouse.brands       IS 'Catálogo de marcas';
COMMENT ON TABLE warehouse.products     IS 'Productos normalizados y validados';
COMMENT ON TABLE warehouse.inventory    IS 'Inventario por almacén';
COMMENT ON TABLE warehouse.product_images IS 'Imágenes de productos';