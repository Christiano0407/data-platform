"""
workers/core/database.py
  - Engine y session de SQLAlchemy | ORM (Object Relational Mapping)
  - Los workers son síncronos (batch) — usar Session normal, no AsyncSession.
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text, Engine
from sqlalchemy.orm import Session, sessionmaker

from workers.core.config import get_settings
from workers.core.logging import get_logger


log = get_logger(__name__)
_engine: Engine | None = None

def get_engine() -> Engine:
    """Engine singleton con connection pooling. Thread-safe."""
    pass
