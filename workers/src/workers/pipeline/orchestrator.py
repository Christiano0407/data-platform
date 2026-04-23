"""
workers/pipeline/orchestrator.py
Orchestrator -- coordina W1 -> W2 -> W3

Es el unico punto de entrada al pipeline. Gestiona:
  - Resolver la ruta del CSV (CLI arg o LOCAL_DATA_PATH del .env)
  - La transaccion de base de datos que abarca los 3 workers
  - El logging de inicio y fin con metricas
  - El manejo de errores y rollback automatico

Uso programatico:
    from workers.pipeline.orchestrator import run_pipeline
    run_pipeline("/mnt/c/Chris/Documents/data_api_v1.csv")
    run_pipeline()   # usa LOCAL_DATA_PATH del .env

Uso desde CLI:
    uv run run-pipeline /mnt/c/Chris/Documents/data_api_v1.csv
    uv run run-pipeline                                           # usa .env  # noqa: W293
"""
