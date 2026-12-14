"""Copas (HUE09), estadisticas (HUE12) e historial (HUE07/18) del estudiante.

Todo se calcula desde `estudiante`, `estudiante_libro`, `cuestionario` y
`estudiante_juego`. Como esas filas nunca se borran, los valores no cambian al
eliminar un libro descargado.
"""

from __future__ import annotations

from repositories import (
    cuestionario_repository,
    estudiante_libro_repository,
    estudiante_repository,
    juego_repository,
)
from services.cuestionario_service import COPAS_POR_CUESTIONARIO
from services.estudiante_libro_service import COPAS_POR_PAGINA
from services import seguimiento_service


def _resumen(id_estudiante: int) -> dict:
    estudiante = estudiante_repository.obtener_por_id(id_estudiante)
    lectura = estudiante_libro_repository.totales(id_estudiante)
    juegos = juego_repository.totales(id_estudiante)
    completados = cuestionario_repository.contar_completados(id_estudiante)
    return {
        "copas_totales": int(estudiante["cantidad_copas"]) if estudiante else 0,
        "copas_lectura": lectura["paginas_leidas"] * COPAS_POR_PAGINA,
        "copas_cuestionario": completados * COPAS_POR_CUESTIONARIO,
        "copas_gastadas": juegos["copas_gastadas"],
        "partidas_jugadas": juegos["partidas_jugadas"],
        "cuestionarios_completados": completados,
        **lectura,
    }


def saldo_copas(id_estudiante: int) -> dict:
    """Saldo actual y de donde salieron las copas (HUE09)."""
    r = _resumen(id_estudiante)
    return {
        "cantidad_copas": r["copas_totales"],
        "copas_lectura": r["copas_lectura"],
        "copas_cuestionario": r["copas_cuestionario"],
        "total_ganadas": r["copas_lectura"] + r["copas_cuestionario"],
        "total_gastadas": r["copas_gastadas"],
    }


def obtener(id_estudiante: int) -> dict:
    """Libros terminados, paginas leidas y demas progreso (HUE12)."""
    r = _resumen(id_estudiante)
    progreso = seguimiento_service.progreso(id_estudiante)
    return {
        "libros_terminados": r["libros_terminados"],
        "paginas_leidas": r["paginas_leidas"],
        "segundos_totales": r["segundos_totales"],
        "minutos_leidos": r["segundos_totales"] // 60,
        "cuestionarios_completados": r["cuestionarios_completados"],
        "copas_totales": r["copas_totales"],
        "copas_ganadas_lectura": r["copas_lectura"],
        "copas_ganadas_cuestionario": r["copas_cuestionario"],
        "copas_gastadas": r["copas_gastadas"],
        "partidas_jugadas": r["partidas_jugadas"],
        "descargas_activas": estudiante_libro_repository.contar_descargas_activas(
            id_estudiante
        ),
        "porcentaje_avance": progreso["porcentaje_avance"],
        "paginas_totales": progreso["paginas_totales"],
    }


def historial(id_estudiante: int) -> dict:
    """Todo lo que el estudiante hizo, incluidos los libros ya eliminados."""
    return {
        "libros": estudiante_libro_repository.listar(id_estudiante),
        "cuestionarios": cuestionario_repository.listar_por_estudiante(id_estudiante),
        "juegos": juego_repository.listar_por_estudiante(id_estudiante),
    }
