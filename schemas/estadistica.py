"""Esquema de estadisticas del estudiante (HUE12)."""

from pydantic import BaseModel


class EstadisticaOut(BaseModel):
    porcentaje_avance: float
    paginas_totales: int
    libros_terminados: int
    paginas_leidas: int
    segundos_totales: int
    minutos_leidos: int
    cuestionarios_completados: int
    copas_totales: int
    copas_ganadas_lectura: int
    copas_ganadas_cuestionario: int
    copas_gastadas: int
    partidas_jugadas: int
    descargas_activas: int
