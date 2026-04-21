"""
workers/pipeline/validators/schemas.py
  - Pydantic v2 models para validar cada fila del CSV. | Tipar los datos
  - RawProductRow  → datos tal como llegan del CSV (todo strings)
  - CleanProductRow → datos después de validación y casteo
  - Usar Expresiones regulares (ReGex)
  - Tipar datos, usando Workers (funciones)
  - SKU (Product unique)
"""

from datetime import date 
from typing import Annotated
from pydantic import BaseModel, Field, field_validator, model_validator


from workers.utils.helpers import (
  parse_bool,
  parse_date,
  parse_decimal,
  parse_int,
  normalize_sku,
  normalize_text,
)

from workers.utils.constants import SKU_PATTERN, DIMENSIONS_PATTERN 
import re


## ---- Tipando con Pydantic 
class RawProductRow(BaseModel):
    """
    Schema de entrada: todo campo es str | None porque viene de un CSV.
    Pydantic NO intenta castear — solo mapea columnas a campos.
    """
 
    model_config = {"str_strip_whitespace": True}
 
    id_producto: str | None = None
    nombre_producto: str | None = None
    descripcion_corta: str | None = None
    precio_usd: str | None = None
    categoria: str | None = None
    stock_disponible: str | None = None
    sku: str | None = None
    fecha_lanzamiento: str | None = None
    activo: str | None = None
    marca: str | None = None
    peso_kg: str | None = None
    dimensiones_cm: str | None = None
    valoracion_promedio: str | None = None
    num_valoraciones: str | None = None
    url_imagen: str | None = None


class CleanProductRow(BaseModel):
    """
    Schema de salida: tipos ya validados y casteados.
    Si la construcción falla, el row se rechaza con el error de Pydantic.
    """

    sku: Annotated[str, Field(min_length=3, max_length=64, pattern=SKU_PATTERN)]
    name: Annotated[str, Field(min_length=1, max_length=255)]
    short_description: str | None = None
    price_usd: Annotated[Decimal, Field(ge=0, le=999_999)]
    category_name: Annotated[str, Field(min_length=1, max_length=120)]
    brand_name: str | None = None
    stock_available: Annotated[int, Field(ge=0)] = 0
    weight_kg: Annotated[Decimal, Field(gt=0)] | None = None
    dimensions_cm: str | None = None
    launch_date: date | None = None
    active: bool = True
    avg_rating: Annotated[Decimal, Field(ge=0, le=5)] | None = None
    num_ratings: Annotated[int, Field(ge=0)] = 0
    url_imagen: str | None = None

    @field_validator("dimensions_cm")
    @classmethod
    def validate_dimensions(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not re.match(DIMENSIONS_PATTERN, v):
            raise ValueError(f"formato inválido: '{v}' (esperado: LxAxA, ej: 30x20x1.5)")
        return v

    @field_validator("url_imagen")
    @classmethod
    def validate_url(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not v.startswith(("http://", "https://")):
            raise ValueError(f"URL inválida: '{v}'")
        return v

    @model_validator(mode="after")
    def validate_rating_consistency(self) -> "CleanProductRow":
        if self.avg_rating is not None and self.num_ratings == 0:
            self.num_ratings = 1  # si hay rating debe haber al menos 1 valoración
        return self

    @classmethod
    def from_raw(cls, raw: RawProductRow) -> "CleanProductRow":
        """
        Convierte un RawProductRow en CleanProductRow.
        Lanza ValidationError de Pydantic si los datos no son válidos.
        """
        sku = normalize_sku(raw.sku)
        if not sku:
            raise ValueError("SKU vacío o nulo")

        price = parse_decimal(raw.precio_usd, field="precio_usd")
        if price is None:
            raise ValueError(f"precio_usd inválido: '{raw.precio_usd}'")

        category = normalize_text(raw.categoria, max_length=120)
        if not category:
            raise ValueError("categoria vacía")

        return cls(
            sku=sku,
            name=normalize_text(raw.nombre_producto, max_length=255) or sku,
            short_description=normalize_text(raw.descripcion_corta, max_length=500),
            price_usd=price,
            category_name=category,
            brand_name=normalize_text(raw.marca, max_length=120),
            stock_available=parse_int(raw.stock_disponible) or 0,
            weight_kg=parse_decimal(raw.peso_kg, field="peso_kg"),
            dimensions_cm=normalize_text(raw.dimensiones_cm),
            launch_date=parse_date(raw.fecha_lanzamiento),
            active=parse_bool(raw.activo) if raw.activo else True,
            avg_rating=parse_decimal(raw.valoracion_promedio, field="valoracion_promedio"),
            num_ratings=parse_int(raw.num_valoraciones) or 0,
            url_imagen=normalize_text(raw.url_imagen),
        )