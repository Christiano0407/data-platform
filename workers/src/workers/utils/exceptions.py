"""
workers/utils/exceptions.py
Excepciones de dominio del pipeline ETL.
Usar excepciones específicas en lugar de Exception genérico
para que el orchestrator pueda tomar decisiones informadas.
"""

class PipelineError(Exception):
    """Base de todas las excepciones del pipeline."""
    pass

class IngestionError(PipelineError):
    """Error en W1: el archivo no existe, el CSV es inválido, o la subida a S3 falló."""
    pass

class ValidationError(PipelineError):
    """Error crítico en W2: el schema del CSV no coincide con lo esperado."""
    pass

class LoadError(PipelineError):
    """Error en W3: fallo al escribir en PostgreSQL o exportar a S3."""
    pass
class StorageError(PipelineError):
    """Error de conectividad o permisos con MinIO/S3."""
    pass
class DatabaseError(PipelineError):
    """Error de conectividad o constraint violation en PostgreSQL."""
    pass
class ConfigurationError(PipelineError):
    """Configuración inválida o variable de entorno faltante."""
    pass
