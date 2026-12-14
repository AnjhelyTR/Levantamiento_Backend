"""Esquemas de `juego` y `estudiante_juego` (HUE10/11)."""

from datetime import datetime

from pydantic import BaseModel


class JuegoOut(BaseModel):
    id_juego: int
    nombre: str
    costo_copas: int
    estado: str
    veces_jugadas: int
    copas_gastadas: int
    fecha_ultima_partida: datetime | None = None
    puede_jugar: bool


class PartidaOut(BaseModel):
    id_juego: int
    nombre: str
    costo_pagado: int
    copas_restantes: int
    veces_jugadas: int
    copas_gastadas: int
    fecha_ultima_partida: datetime | None = None
