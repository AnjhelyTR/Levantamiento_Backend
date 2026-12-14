"""Esquemas de `cuestionario`, `pregunta` y `opcion` (HUE06/08)."""

from pydantic import BaseModel, Field


class OpcionOut(BaseModel):
    """Opcion SIN `es_correcta`: la respuesta nunca viaja al cliente."""

    id_opcion: int
    texto: str


class PreguntaOut(BaseModel):
    id_pregunta: int
    orden: int
    enunciado: str
    opciones: list[OpcionOut]


class CuestionarioOut(BaseModel):
    id_cuestionario: int
    id_libro: int
    titulo: str
    intentos: int
    total: int
    preguntas: list[PreguntaOut]


class RespuestaIn(BaseModel):
    id_pregunta: int
    id_opcion: int


class CuestionarioResponder(BaseModel):
    respuestas: list[RespuestaIn] = Field(default_factory=list)


class CuestionarioResultado(BaseModel):
    nota: float
    nivel: str
    id_cuestionario: int
    id_libro: int
    aciertos: int
    total: int
    intentos: int
    copas_ganadas: int
    copas_totales: int
