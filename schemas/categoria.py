"""Esquema de `categoria` (HUE02 / HUD02)."""

from pydantic import BaseModel


class CategoriaOut(BaseModel):
    id_categoria: int
    nombre: str
    descripcion: str | None = None
    estado: str
    id_tipo_texto: int
    tipo_texto: str | None = None
