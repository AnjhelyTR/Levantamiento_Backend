"""Esquema del saldo de copas (HUE09)."""

from pydantic import BaseModel


class CopaSaldoOut(BaseModel):
    cantidad_copas: int
    copas_lectura: int
    copas_cuestionario: int
    total_ganadas: int
    total_gastadas: int
