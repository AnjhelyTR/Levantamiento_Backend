"""Repositorio de `autor` y `autor_libro`: SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database


def buscar_activo(nombres: str, apellidos: str | None, conexion=None) -> dict | None:
    """Autor activo con el mismo nombre (sin distinguir apellido vacio de NULL)."""
    return database.consultar_uno(
        """
        SELECT id_autor, nombres, apellidos, estado
        FROM autor
        WHERE nombres = %s AND COALESCE(apellidos, '') = %s AND estado = 'AC'
        ORDER BY id_autor ASC
        LIMIT 1
        """,
        (nombres, apellidos or ""),
        conexion,
    )


def crear(nombres: str, apellidos: str | None, conexion=None) -> int:
    _, id_autor = database.ejecutar(
        "INSERT INTO autor (nombres, apellidos, estado) VALUES (%s, %s, 'AC')",
        (nombres, apellidos or None),
        conexion,
    )
    return id_autor


def vincular_libro(id_autor: int, id_libro: int, conexion=None) -> None:
    database.ejecutar(
        "INSERT INTO autor_libro (id_autor, id_libro, estado) VALUES (%s, %s, 'AC')",
        (id_autor, id_libro),
        conexion,
    )
