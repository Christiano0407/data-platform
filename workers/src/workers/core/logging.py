"""
workers/core/logging.py
  - Arrancar procesos (leer en dev - staying - Production)
  - Saber cuándo comienza & Termina | Performance
  - Configuración de structlog para logging estructurado JSON.
  - ORM ..?
  - En desarrollo: salida bonita en consola.
  - En producción: JSON puro para ingestión por Datadog / CloudWatch.
"""

import logging

import structlog

from workers.core.config import get_settings


def setup_logging() -> None:
  """ Inicializar structlog. Llamar una sola vez al arrancar el proceso. """
  settings = get_settings()
  level = getattr(logging, settings.log_level, logging.INFO)

  shared_processors: list = [
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso"),
    structlog.processors.StackInfoRenderer(),
  ]

  if settings.log_format == "json":
      # Producción: JSON por línea — compatible con cualquier SIEM/log aggregator
      renderer = structlog.processors.JSONRenderer()
  else:
      # Desarrollo: pretty console con colores
      renderer = structlog.dev.ConsoleRenderer(colors=True)

  structlog.configure(
      processors=[
          *shared_processors,
          structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
      ],
      wrapper_class=structlog.stdlib.BoundLogger,
      context_class=dict,
      logger_factory=structlog.stdlib.LoggerFactory(),
      cache_logger_on_first_use=True,
  )

  formatter = structlog.stdlib.ProcessorFormatter(
      processors=[
          structlog.stdlib.ProcessorFormatter.remove_processors_meta,
          renderer,
      ],
      foreign_pre_chain=shared_processors,
  )

  handler = logging.StreamHandler()
  handler.setFormatter(formatter)

  root = logging.getLogger()
  root.handlers = [handler]
  root.setLevel(level)

  # Silenciar librerías ruidosas en producción
  logging.getLogger("boto3").setLevel(logging.WARNING)
  logging.getLogger("botocore").setLevel(logging.WARNING)
  logging.getLogger("urllib3").setLevel(logging.WARNING)
  logging.getLogger("sqlalchemy.engine").setLevel(
      logging.DEBUG if settings.db_echo_sql else logging.WARNING
  )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
  """Factory helper — usar en cada módulo:  log = get_logger(__name__)"""
  return structlog.get_logger(name)
