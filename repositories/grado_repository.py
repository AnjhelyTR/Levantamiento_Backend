"""Repositorio de `grado`: SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database


def listar_activos() -> list[dict]:
    return database.consultar(
        """
        SELECT id_grado, nombres, nivel, estado
        FROM grado
        WHERE estado = 'AC'
        ORDER BY id_grado ASC
        """
    )


def existe_activo(id_grado: int) -> bool:
    fila = database.consultar_uno(
        "SELECT 1 AS existe FROM grado WHERE id_grado = %s AND estado = 'AC'",
        (id_grado,),
    )
    return fila is not None


def obtener_activo(id_grado: int) -> dict | None:
    return database.consultar_uno(
        "SELECT id_grado, nombres, nivel, estado FROM grado "
        "WHERE id_grado = %s AND estado = 'AC'",
        (id_grado,),
    )
