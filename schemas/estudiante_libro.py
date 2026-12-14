"""Esquemas de `estudiante_libro`: descargas (HUE13-19) y lectura (HUE05)."""

from datetime import datetime

from pydantic import BaseModel, Field


class EstudianteLibroOut(BaseModel):
    id_estudiante: int
    id_libro: int
    titulo: str
    total_paginas: int
    estado_descarga: str  # 'SI' | 'NO'
    fecha_descarga: datetime | None = None
    fecha_eliminacion: datetime | None = None
    paginas_leidas: int
    terminado: str  # 'SI' | 'NO'
    fecha_terminado: datetime | None = None
    pagina_actual: int
    tiempo_lectura: int  # segundos acumulados
    fecha_ultima_lectura: datetime | None = None
    estado: str


class DescargasOut(BaseModel):
    """Libros descargados + contador tipo "7 de 10" (HUE13)."""

    libros: list[EstudianteLibroOut]
    descargas_activas: int
    limite_descargas: int


class LecturaCreate(BaseModel):
    numero_pagina: int = Field(ge=1)
    segundos: int = Field(ge=1, le=3600)


class LecturaOut(BaseModel):
    id_libro: int
    numero_pagina: int
    copas_ganadas: int
    copas_totales: int
    paginas_leidas: int
    pagina_actual: int
    tiempo_lectura: int
    cuestionario_disponible: bool
