"""Esquemas de `docente` (gestion de docentes).

La contrasena solo viaja en la peticion (POST/PUT): `DocenteOut` nunca la
incluye. `id_docente` lo genera la BD (AUTO_INCREMENT).
"""

from pydantic import BaseModel, Field


class DocenteCreate(BaseModel):
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    correo: str = Field(min_length=1, max_length=150)
    contrasena: str = Field(min_length=1, max_length=64)
    id_institucion: int | None = None


class DocenteUpdate(BaseModel):
    """Todos los campos son opcionales: lo que no se envia se conserva."""

    nombres: str | None = Field(default=None, min_length=1, max_length=100)
    apellidos: str | None = Field(default=None, min_length=1, max_length=100)
    correo: str | None = Field(default=None, min_length=1, max_length=150)
    contrasena: str | None = Field(default=None, min_length=1, max_length=64)
    estado: str | None = None
    id_institucion: int | None = None


class DocenteOut(BaseModel):
    id_docente: int
    nombres: str
    apellidos: str
    correo: str
    estado: str
    id_institucion: int | None = None
