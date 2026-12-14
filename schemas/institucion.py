"""Esquemas de `institucion_educativa` (solo lectura)."""

from pydantic import BaseModel


class InstitucionOut(BaseModel):
    id_institucion: int
    numero: str | None = None
    nombre: str
    direccion: str | None = None
    estado: str
    id_distrito: int
