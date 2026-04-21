"""
workers/utils/helpers.py
  - Funciones utilitarias "extra" (complementar procesos) puras (sin efectos secundarios, sin dependencias externas).
  - Fáciles de testear unitariamente.
"""

import re
from datetime import date, timezone, datetime
from decimal import Decimal, InvalidOperation
 
 
def parse_bool(value: str | None) -> bool | None:
    """Convierte strings comunes de booleano a bool. Retorna None si ambiguo."""
    if value is None:
        return None
    normalized = str(value).strip().upper()
    if normalized in {"TRUE", "1", "YES", "SI", "S", "Y"}:
        return True
    if normalized in {"FALSE", "0", "NO", "N"}:
        return False
    return None
 
 
def parse_decimal(value: str | None, *, field: str = "") -> Decimal | None:
    """
    Convierte string a Decimal. Maneja comas como separador decimal.
    Retorna None si el valor es vacío o inválido.
    """
    if value is None or str(value).strip() == "":
        return None
    cleaned = str(value).strip().replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None
 
 
def parse_int(value: str | None) -> int | None:
    """Convierte string a int. Retorna None si inválido."""
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return None
 
 
def parse_date(value: str | None) -> date | None:
    """
    Intenta parsear fecha en múltiples formatos comunes.
    Retorna None si no puede parsear.
    """
    if value is None or str(value).strip() == "":
        return None
    formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d"]
    cleaned = str(value).strip()
    for fmt in formats:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None
 
 
def normalize_sku(value: str | None) -> str | None:
    """Normaliza SKU: strip + uppercase. Retorna None si vacío."""
    if value is None:
        return None
    result = str(value).strip().upper()
    return result or None
 
 
def normalize_text(value: str | None, *, max_length: int | None = None) -> str | None:
    """Strip de espacios. Opcionalmente trunca al max_length."""
    if value is None:
        return None
    result = str(value).strip()
    if not result:
        return None
    if max_length is not None:
        result = result[:max_length]
    return result
 
 
def slugify(text: str) -> str:
    """Genera un slug URL-friendly a partir de un texto."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return re.sub(r"^-+|-+$", "", text)
 
 
def now_utc() -> datetime:
    """Retorna el momento actual en UTC (timezone-aware)."""
    return datetime.now(timezone.utc)
 
 
def format_s3_key(prefix: str, filename: str, *, ts: datetime | None = None) -> str:
    """
    Genera una clave S3 con timestamp para evitar colisiones.
    Ejemplo: products/20240115_143022_productos.csv
    """
    ts = ts or now_utc()
    timestamp = ts.strftime("%Y%m%d_%H%M%S")
    return f"{prefix}/{timestamp}_{filename}"
