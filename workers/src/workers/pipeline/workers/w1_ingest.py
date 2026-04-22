"""
workers/pipeline/workers/w1_ingest.py
  Worker 1 — Ingesta

    Responsabilidades:
      1. Validar que el CSV existe y tiene las columnas esperadas
      2. Subir el archivo original (sin modificar) a MinIO bucket raw/ [Archivo crudo]
      3. Cargar todas las filas como TEXT en raw.products_staging
      4. Crear el registro en audit.pipeline_runs con estado 'running'

    No transforma ni valida tipos — eso es W2.
"""
