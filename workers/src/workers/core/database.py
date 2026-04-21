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
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.db_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            echo=settings.db_echo_sql,
            pool_pre_ping=True,
        )
        log.info("database_engine_created", host=settings.db_host, port=settings.db_port, db=settings.db_name)
    return _engine


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Context manager for database sessions. Use like:
    
    with get_session() as session:
        session.query(Model).all()
    """
    engine = get_engine()
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        log.error("session_rollback", error=str(e))
        raise
    finally:
        session.close()


def test_connection() -> bool:
    """Test database connectivity. Returns True if successful."""
    try:
        with get_session() as session:
            session.execute(text("SELECT 1"))
        log.info("database_connection_ok")
        return True
    except Exception as e:
        log.error("database_connection_failed", error=str(e))
        return False
