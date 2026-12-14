"""Catalogos de apoyo: `grado`, `tipo_texto` y `categoria` (HUE02 / HUD02)."""

from __future__ import annotations

from repositories import categoria_repository, grado_repository, tipo_texto_repository


def listar_grados() -> list[dict]:
    return grado_repository.listar_activos()


def listar_tipos_texto() -> list[dict]:
    """Tipos de texto activos para que el docente elija materiales (HUD02)."""
    return tipo_texto_repository.listar_activos()


def listar_categorias(id_tipo_texto: int | None = None) -> list[dict]:
    return categoria_repository.listar_activas(id_tipo_texto)


def categorias_de_tipo_texto(id_tipo_texto: int) -> list[dict] | None:
    """Categorias de un tipo de texto; None si el tipo no existe o esta inactivo."""
    if tipo_texto_repository.obtener_activo(id_tipo_texto) is None:
        return None
    return categoria_repository.listar_activas(id_tipo_texto)
