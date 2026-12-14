"""Repositorio de `tipo_texto` (HUD02): SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database


def listar_activos() -> list[dict]:
    return database.consultar(
        """
        SELECT id_tipo_texto, nombres, descripcion, estado
        FROM tipo_texto
        WHERE estado = 'AC'
        ORDER BY nombres ASC
        """
    )


def obtener_activo(id_tipo_texto: int) -> dict | None:
    return database.consultar_uno(
        """
        SELECT id_tipo_texto, nombres, descripcion, estado
        FROM tipo_texto
        WHERE id_tipo_texto = %s AND estado = 'AC'
        """,
        (id_tipo_texto,),
    )
