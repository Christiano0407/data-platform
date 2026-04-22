"""
Process: ETL [Extract - Transform - Load]
workers/pipeline/workers/w1_ingest.py
  Worker 1 — Ingesta

    Responsabilidades:
      1. Validar que el CSV existe y tiene las columnas esperadas
      2. Subir el archivo original (sin modificar) a MinIO bucket raw/ [Archivo crudo]
      3. Cargar todas las filas como TEXT en raw.products_staging
      4. Crear el registro en audit.pipeline_runs con estado 'running'

    No transforma ni valida tipos — eso es W2.
"""

from __future__ import annotations
from pathlib import Path
from sqlalchemy.orm import Session
from workers.core.config import get_settings
from workers.core.logging import get_logger
from workers.storage import s3_minio
from workers.storage.repositories import PipelineRunRepository, StagingProducts
from workers.utils.constants import EXPECTED_CSV_COLUMNS
from workers.utils.exceptions import IngestionError
from workers.utils.helpers import format_s3_key

import pathlib as pd

logger = get_logger(__name__)