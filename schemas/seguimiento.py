from datetime import datetime
from typing import Literal
from pydantic import BaseModel

Nivel = Literal["bajo", "intermedio", "alto"]


class ProgresoEstudianteOut(BaseModel):
    id_estudiante: int
    nombre: str
    paginas_leidas: int
    paginas_totales: int
    libros_iniciados: int
    porcentaje_avance: float
    ultima_nota: float | None
    ultimo_nivel: Nivel | None


class NotificacionOut(BaseModel):
    id_notificacion: int
    id_estudiante: int
    estudiante: str
    libro: str
    intento: int
    aciertos: int
    total: int
    nota: float
    nivel: Nivel
    creado_en: datetime
    leida_en: datetime | None


class SeguimientoOut(BaseModel):
    estudiantes: list[ProgresoEstudianteOut]
    notificaciones: list[NotificacionOut]
    sin_leer: int
