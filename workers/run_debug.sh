#!/bin/sh
cd /app/src
echo "=== INICIO PIPELINE ==="
/app/.venv/bin/python -c "
from workers.pipeline.orchestrator import run_pipeline
from workers.core.logging import setup_logging
setup_logging()
run_pipeline()
"
echo "=== FIN ==="