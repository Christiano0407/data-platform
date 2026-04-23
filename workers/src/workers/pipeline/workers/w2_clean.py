"""
workers/pipeline/workers/w2_clean.py
Worker 2 — Limpieza y Normalización

  Responsabilidades:
    1. Leer filas de raw.products_staging para el batch_id dado
    2. Castear y validar cada fila con Pydantic (RawProductRow → CleanProductRow)
    3. Aplicar reglas de negocio (rules.py)
    4. Separar en valid_rows y rejected_rows
    5. Registrar los rechazos en audit.rejected_rows

  - ORM con sqlalchemy
  - Usa Polars para el procesamiento en memoria (más rápido que pandas para
    operaciones de transformación sobre DataFrames grandes).
"""
from __future__ import annotations

from dataclasses import dataclass

import polars as pl
from pydantic import ValidationError
from sqlalchemy.orm import Session

from workers.core.logging import get_logger
from workers.pipeline.validators.rules import run_all_rules
from workers.pipeline.validators.schemas import CleanProductRow, RawProductRow
from workers.storage.repositories import PipelineRunRepository, StagingProducts, CatalogRepository
