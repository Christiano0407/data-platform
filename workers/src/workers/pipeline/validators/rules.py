"""
workers/pipeline/validators/rules.py
  - Reglas de negocio reutilizables, separadas del schema Pydantic.
  - Vamos usar el tipado (ya hicimos)
  - Estas reglas pueden cambiar sin modificar el schema de datos.
"""

 
from dataclasses import dataclass
from decimal import Decimal
 
from workers.pipeline.validators.schemas import CleanProductRow
 
 
@dataclass(frozen=True)
class RejectionReason:
    field: str
    message: str
 
    def __str__(self) -> str:
        return f"{self.field}: {self.message}"
 
 
def validate_price_range(
    row: CleanProductRow,
    *,
    min_price: Decimal = Decimal("0.01"),
    max_price: Decimal = Decimal("999_999"),
) -> list[RejectionReason]:
    """Precio debe estar dentro de rango de negocio."""
    issues: list[RejectionReason] = []
    if row.price_usd < min_price:
        issues.append(RejectionReason("price_usd", f"precio {row.price_usd} < mínimo {min_price}"))
    if row.price_usd > max_price:
        issues.append(RejectionReason("price_usd", f"precio {row.price_usd} > máximo {max_price}"))
    return issues
 
 
def validate_stock_consistency(row: CleanProductRow) -> list[RejectionReason]:
    """Productos activos deberían tener stock o fecha de lanzamiento futura."""
    issues: list[RejectionReason] = []
    if row.active and row.stock_available == 0 and row.launch_date is None:
        issues.append(
            RejectionReason("stock_available", "producto activo sin stock ni fecha de lanzamiento")
        )
    return issues
 
 
def run_all_rules(row: CleanProductRow) -> list[RejectionReason]:
    """
    Ejecuta todas las reglas de negocio sobre una fila ya validada por Pydantic.
    Retorna lista de razones de rechazo (vacía = fila válida).
    """
    issues: list[RejectionReason] = []
    issues.extend(validate_price_range(row))
    issues.extend(validate_stock_consistency(row))
    return issues