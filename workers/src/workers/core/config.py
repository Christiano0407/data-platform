"""
  workers/core/config.py
  - Única fuente de verdad para configuración [DB & Storage s3]
  - Todas las variables vienen de .env — nunca hardcodeadas.
"""

from __future__ import annotations
import warnings
from pathlib import Path
from functools import lru_cache
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
  model_config = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
    case_sensitive=False,
    extra="ignore",
  )
  # ==== App Web ====
  environment: str = "development"
  worker_version: str = "1.0.0"
  log_level: str = "INFO"
  log_format: str = "json"  # json | console #
  # === DB Postgres ===
  db_host: str = "localhost"
  db_port: int = 5436
  db_name: str = "data_travel_db"
  db_user: str = "travel"
  db_password: str ="" # dev #
  db_pool_size: int = 5
  db_max_overflow: int = 10
  db_echo_sql: bool = False
  # ---- Minio / Storage s3 ----
  minio_endpoint: str = "http://minio:9000"
  minio_access_key: str = ""
  minio_secret_key: str = ""
  minio_bucket_raw: str = "raw"
  minio_bucket_processed: str = "processed"
  minio_bucket_images: str = "images"
  ### === ---- ENV + Path CSV
  # Fuente de datos del CSV
    # data_source=local  -> archivo en LOCAL_DATA_PATH (tu computadora)
    # data_source=s3     -> archivo ya en MinIO (futuro)
  data_source: str = "local"
  local_data_path: str = ""
  # === ---- Pipeline ---- ===
  pipeline_batch_size: int = 500 # rows for insert batch
  pipeline_csv_encoding: str = "utf-8-sig"
  pipeline_max_price_usd: float = 999_999.99
  pipeline_max_rating: float = 5.0

  ## ---- === Computer Properties === ---- ##
  @property
  def db_url(self) -> str:
    return (
      f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
      f"@{self.db_host}:{self.db_port}/{self.db_name}"
    )

  # = Production / Deploy = #
  @property
  def is_production(self) -> bool:
    return self.environment == "production"

  # === Resolve CSV Path === #
  @property
  def resolved_csv_path(self) -> Path | None:
    """
        Retorna el Path al CSV cuando data_source=local.
        None cuando data_source=s3 (el CSV ya esta en MinIO).

        Orden de prioridad en el orchestrator:
          1. Argumento explicito CLI       uv run scripts/run_pipeline.py <path>
          2. LOCAL_DATA_PATH del .env      este property (fallback)
        """
    if self.data_source != "local":
      return None
    if not self.local_data_path:
      return None
    return Path(self.local_data_path)

  ## ---- === Validators | Life Environment Circle Software === ---- ##
  @field_validator("environment")
  @classmethod
  def validate_environment(cls, v:str) -> str:
    allowed = {"development", "staging", "production"}
    if v not in allowed:
      raise ValueError(f"Environment must be one of {allowed}, get `{v}` ")
    return v

  @field_validator("log_level")
  @classmethod
  def validate_log_level(cls, val: str) -> str:
    return val.upper()

  @model_validator(mode="after")
  def validate_credentials(self) -> str:
    if self.is_production:
      if not self.db_password:
        raise ValueError("db_password is required in production")
      if not self.minio_access_key or not self.minio_secret_key:
        raise ValueError("MiniO Credentials are required in Production")
    return self


@lru_cache
def get_settings() -> Settings:
    """Singleton cacheado. Usar en toda la app con Depends o llamada directa."""
    return Settings()
