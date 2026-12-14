"""Reglas de negocio de `juego` (HUE10/11): cada partida cuesta `costo_copas`.

La partida descuenta `estudiante.cantidad_copas` y suma `veces_jugadas`,
`copas_gastadas` y `fecha_ultima_partida` en `estudiante_juego`. Las partidas
jugadas sin conexion se envian igual al reconectar.
"""

from __future__ import annotations

from repositories import database, estudiante_repository, juego_repository
from services.excepciones import ConflictoDeNegocio


def listar(id_estudiante: int) -> list[dict]:
    """Juegos activos con su costo y si el saldo alcanza (HUE11)."""
    estudiante = estudiante_repository.obtener_por_id(id_estudiante)
    saldo = int(estudiante["cantidad_copas"]) if estudiante else 0
    return [
        {**juego, "puede_jugar": saldo >= int(juego["costo_copas"])}
        for juego in juego_repository.listar_con_progreso(id_estudiante)
    ]


def jugar(id_estudiante: int, id_juego: int) -> dict | None:
    """Cobra una partida (HUE10); None si el juego no existe o esta inactivo."""
    with database.transaccion() as conexion:
        juego = juego_repository.obtener_activo(id_juego, conexion)
        if juego is None:
            return None
        costo = int(juego["costo_copas"])

        if not estudiante_repository.descontar_copas(id_estudiante, costo, conexion):
            estudiante = estudiante_repository.obtener_por_id(id_estudiante, conexion)
            saldo = int(estudiante["cantidad_copas"]) if estudiante else 0
            raise ConflictoDeNegocio(
                f"Te faltan {costo - saldo} copas para jugar este juego"
            )

        juego_repository.registrar_partida(id_estudiante, id_juego, costo, conexion)
        progreso = juego_repository.obtener_progreso(id_estudiante, id_juego, conexion)
        estudiante = estudiante_repository.obtener_por_id(id_estudiante, conexion)

    return {
        "id_juego": id_juego,
        "nombre": juego["nombre"],
        "costo_pagado": costo,
        "copas_restantes": int(estudiante["cantidad_copas"]) if estudiante else 0,
        "veces_jugadas": int(progreso["veces_jugadas"]) if progreso else 1,
        "copas_gastadas": int(progreso["copas_gastadas"]) if progreso else costo,
        "fecha_ultima_partida": progreso["fecha_ultima_partida"] if progreso else None,
    }
