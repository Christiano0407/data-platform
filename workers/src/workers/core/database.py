"""
workers/core/database.py
  - Engine y session de SQLAlchemy | ORM (Object Relational Mapping)
  - Los workers son síncronos (batch) — usar Session normal, no AsyncSession.
"""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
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
            pool_pre_ping = True, # Reconecta si la conexión murió
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            echo=settings.db_echo_sql,
            connect_args={
                "connect_timeout":10,
                "application_name": "data-travel-db"
            },
        )
        log.info(
            "database.engine_created",
            host=settings.db_host,
            port=settings.db_port,
            db=settings.db_name,
        )
    return _engine


def get_session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), autocommit=False, autoflush=False)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
      Context manager para sesiones con commit/rollback automático.

      Uso:
          with get_session() as session:
              session.execute(text("SELECT 1"))
    """
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        log.error("session_rollback", error=str(e))
        raise
    finally:
        session.close()


def test_check_connection() -> bool:
    """
      - Test database connectivity. Returns True if successful.
      - Health check de la conexión a la DB. Retorna True si OK
    """
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        log.error("database_connection_failed", error=str(e))
        return False
