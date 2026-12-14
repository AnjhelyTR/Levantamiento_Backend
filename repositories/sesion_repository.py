"""Repositorio de `sesion` (tokens Bearer de 24 h): SOLO SQL puro.

Tabla tecnica fuera del diagrama de 16. `tipo_usuario` es 'ES' (estudiante)
o 'DO' (docente) e `id_usuario` apunta a la tabla correspondiente.
"""

from __future__ import annotations

from repositories import database


def crear(token: str, tipo_usuario: str, id_usuario: int, expira_en) -> None:
    database.ejecutar(
        """
        INSERT INTO sesion (token, tipo_usuario, id_usuario, expira_en)
        VALUES (%s, %s, %s, %s)
        """,
        (token, tipo_usuario, id_usuario, expira_en),
    )


def buscar_por_token(token: str) -> dict | None:
    return database.consultar_uno(
        """
        SELECT id_sesion, token, tipo_usuario, id_usuario, expira_en
        FROM sesion
        WHERE token = %s
        """,
        (token,),
    )


def eliminar_por_token(token: str) -> bool:
    """Borrado fisico: los tokens no son historial."""
    afectadas, _ = database.ejecutar("DELETE FROM sesion WHERE token = %s", (token,))
    return afectadas > 0


def eliminar_expiradas() -> int:
    afectadas, _ = database.ejecutar("DELETE FROM sesion WHERE expira_en <= NOW()")
    return afectadas
