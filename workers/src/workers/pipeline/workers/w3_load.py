"""
workers/pipeline/workers/w3_load.py
Worker 3 — Carga

  Responsabilidades:
    1. Upsert de categorías, marcas, productos, inventario e imágenes en PostgreSQL
    2. Exportar el dataset validado a MinIO/processed/ en formato Parquet
    3. Actualizar audit.pipeline_runs con métricas finales (done en orchestrator)

  Recibe CleanProductRow[] del W2 — ya validados y casteados.
"""
