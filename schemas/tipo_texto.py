"""Esquema de `tipo_texto` (HUD02)."""

from pydantic import BaseModel


class TipoTextoOut(BaseModel):
    id_tipo_texto: int
    nombres: str
    descripcion: str | None = None
    estado: str
