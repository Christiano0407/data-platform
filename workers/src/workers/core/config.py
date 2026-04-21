"""
  - workers/core/config.py
  - Única fuente de verdad para configuración.
  - Todas las variables vienen de .env — nunca hardcodeadas.
"""

from functools import lru_cache
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingConfigDict

