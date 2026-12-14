"""Repositorio de `categoria` (HUE02 / HUD02): SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database


def listar_activas(id_tipo_texto: int | None = None) -> list[dict]:
    sql = """
        SELECT c.id_categoria, c.nombre, c.descripcion, c.estado,
               c.id_tipo_texto, t.nombres AS tipo_texto
        FROM categoria c
        JOIN tipo_texto t ON t.id_tipo_texto = c.id_tipo_texto
        WHERE c.estado = 'AC' AND t.estado = 'AC'
    """
    parametros: tuple = ()
    if id_tipo_texto is not None:
        sql += " AND c.id_tipo_texto = %s"
        parametros = (id_tipo_texto,)
    sql += " ORDER BY c.nombre ASC"
    return database.consultar(sql, parametros)


def obtener_activa(id_categoria: int) -> dict | None:
    """Categoria activa con su tipo de texto, o None."""
    return database.consultar_uno(
        """
        SELECT c.id_categoria, c.nombre, c.id_tipo_texto, t.nombres AS tipo_texto
        FROM categoria c
        JOIN tipo_texto t ON t.id_tipo_texto = c.id_tipo_texto
        WHERE c.id_categoria = %s AND c.estado = 'AC' AND t.estado = 'AC'
        """,
        (id_categoria,),
    )
