"""Esquema de `grado`."""

from pydantic import BaseModel


class GradoOut(BaseModel):
    id_grado: int
    nombres: str
    nivel: str
    estado: str
