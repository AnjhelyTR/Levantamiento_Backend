"""Repositorio de `institucion_educativa`: SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database

_SELECT = """
    SELECT id_institucion, numero, nombre, direccion, estado, id_distrito
    FROM institucion_educativa
"""


def listar(estado: str | None = None) -> list[dict]:
    """Instituciones ordenadas por nombre (selector del registro de docente)."""
    if estado is None:
        return database.consultar(_SELECT + " ORDER BY nombre")
    return database.consultar(_SELECT + " WHERE estado = %s ORDER BY nombre", (estado,))


def obtener_por_id(id_institucion: int) -> dict | None:
    return database.consultar_uno(
        _SELECT + " WHERE id_institucion = %s", (id_institucion,)
    )
