"""Reglas de negocio de `institucion_educativa` (solo consulta)."""

from __future__ import annotations

from repositories import institucion_repository

ESTADOS = ("AC", "IN")


def listar(estado: str | None = None) -> list[dict]:
    if estado is not None and estado not in ESTADOS:
        raise ValueError("El estado debe ser AC o IN")
    return institucion_repository.listar(estado)


def obtener(id_institucion: int) -> dict | None:
    return institucion_repository.obtener_por_id(id_institucion)
