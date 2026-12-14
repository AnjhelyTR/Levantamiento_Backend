"""Esquema del historial (HUE07/18): lo que se conserva aunque se elimine un libro."""

from datetime import datetime

from pydantic import BaseModel

from schemas.estudiante_libro import EstudianteLibroOut


class HistorialCuestionario(BaseModel):
    id_cuestionario: int
    id_libro: int
    libro: str
    titulo: str
    intentos: int


class HistorialJuego(BaseModel):
    id_juego: int
    nombre: str
    veces_jugadas: int
    copas_gastadas: int
    fecha_ultima_partida: datetime | None = None


class HistorialOut(BaseModel):
    libros: list[EstudianteLibroOut]
    cuestionarios: list[HistorialCuestionario]
    juegos: list[HistorialJuego]
