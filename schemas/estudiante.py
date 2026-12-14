"""Esquemas de `estudiante` (gestion del docente y perfil del estudiante)."""

from datetime import date

from pydantic import BaseModel, Field


class EstudianteCreate(BaseModel):
    dni: str = Field(min_length=1, max_length=15)
    nombres: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=100)
    fecha_nacimiento: date | None = None
    clave: str = Field(min_length=1, max_length=32)
    id_grado: int


class EstudianteVincular(BaseModel):
    """DNI (8 digitos) de un estudiante ya registrado."""

    dni: str = Field(min_length=1, max_length=15)


class EstudianteUpdate(BaseModel):
    nombres: str | None = Field(default=None, min_length=1, max_length=100)
    apellidos: str | None = Field(default=None, min_length=1, max_length=100)
    fecha_nacimiento: date | None = None
    clave: str | None = Field(default=None, min_length=1, max_length=32)
    id_grado: int | None = None
    estado: str | None = None


class EstudianteOut(BaseModel):
    id_estudiante: int
    dni: str
    nombres: str
    apellidos: str
    fecha_nacimiento: date | None = None
    cantidad_copas: int
    estado: str
    id_docente: int | None = None
    id_grado: int
    grado: str | None = None


LIMITE_FILAS_IMPORTACION = 500


class FilaImportada(BaseModel):
    """Una fila del Excel del docente. Se valida fila por fila en el servicio
    (no aqui) para que una fila mala no rechace todo el lote con un 422."""

    dni: str
    nombres: str
    apellidos: str
    grado: str | int  # "3", "3°" o 3
    fila: int | None = Field(default=None, ge=1)  # numero de fila en el Excel


class ImportarIn(BaseModel):
    filas: list[FilaImportada] = Field(min_length=1, max_length=LIMITE_FILAS_IMPORTACION)


class FilaRechazada(BaseModel):
    fila: int
    dni: str | None = None
    motivo: str


class ImportarOut(BaseModel):
    creados: int
    actualizados: int
    rechazados: list[FilaRechazada]


class PerfilOut(EstudianteOut):
    """Perfil (HUE13): datos, edad e indicador de cupo tipo "7 de 10"."""

    edad: int | None = None
    descargas_activas: int
    limite_descargas: int
