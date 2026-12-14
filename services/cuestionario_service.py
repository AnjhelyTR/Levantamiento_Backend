"""Reglas de negocio de `cuestionario` (HUE06/08).

Hay un cuestionario por (estudiante, libro). Sus preguntas y opciones salen
del archivo del libro (`libro.archivo_url`) y se copian a las tablas
`cuestionario` / `pregunta` / `opcion` cuando el estudiante llega a la ultima
pagina. Completarlo por primera vez (`intentos` pasa de 0 a 1) da 5 copas y
marca el libro como terminado; los reintentos no dan copas.
"""

from __future__ import annotations

from repositories import (
    archivo_libro_repository,
    cuestionario_repository,
    database,
    estudiante_libro_repository,
    estudiante_repository,
    libro_repository,
    seguimiento_repository,
)
from services.seguimiento_service import calificar
from services.excepciones import ConflictoDeNegocio

COPAS_POR_CUESTIONARIO = 5


def _preguntas_validas(archivo: dict | None) -> tuple[str, list[dict]] | None:
    """Titulo y preguntas del archivo del libro, o None si no trae cuestionario."""
    cuestionario = archivo.get("cuestionario") if archivo else None
    if not isinstance(cuestionario, dict):
        return None
    preguntas = [
        {
            "enunciado": str(p["enunciado"]),
            "opciones": [
                {"texto": str(o["texto"]), "es_correcta": bool(o.get("es_correcta"))}
                for o in p["opciones"]
                if isinstance(o, dict) and o.get("texto")
            ],
        }
        for p in cuestionario.get("preguntas", [])
        if isinstance(p, dict) and p.get("enunciado") and isinstance(p.get("opciones"), list)
    ]
    preguntas = [p for p in preguntas if len(p["opciones"]) >= 2]
    if not preguntas:
        return None
    return str(cuestionario.get("titulo") or "Cuestionario"), preguntas


def crear_si_falta(id_estudiante: int, id_libro: int, archivo_url: str | None, conexion) -> bool:
    """Crea el cuestionario del estudiante para ese libro si aun no existe."""
    if cuestionario_repository.obtener_por_libro(id_estudiante, id_libro, conexion):
        return False
    datos = _preguntas_validas(archivo_libro_repository.leer(archivo_url))
    if datos is None:
        return False
    titulo, preguntas = datos
    cuestionario_repository.crear(id_estudiante, id_libro, titulo, preguntas, conexion)
    return True


def existe(id_estudiante: int, id_libro: int) -> bool:
    return cuestionario_repository.obtener_por_libro(id_estudiante, id_libro) is not None


def obtener_de_libro(id_estudiante: int, id_libro: int) -> dict | None:
    """Cuestionario del libro SIN las respuestas correctas (HUE06)."""
    if libro_repository.obtener(id_estudiante, id_libro) is None:
        return None
    cuestionario = cuestionario_repository.obtener_por_libro(id_estudiante, id_libro)
    if cuestionario is None:
        raise ConflictoDeNegocio("Termina el libro antes de hacer el cuestionario")

    preguntas = cuestionario_repository.listar_preguntas(cuestionario["id_cuestionario"])
    return {
        "id_cuestionario": cuestionario["id_cuestionario"],
        "id_libro": cuestionario["id_libro"],
        "titulo": cuestionario["titulo"],
        "intentos": cuestionario["intentos"],
        "total": len(preguntas),
        "preguntas": [
            {
                "id_pregunta": p["id_pregunta"],
                "orden": p["orden"],
                "enunciado": p["enunciado"],
                "opciones": [
                    {"id_opcion": o["id_opcion"], "texto": o["texto"]}
                    for o in p["opciones"]
                ],
            }
            for p in preguntas
        ],
    }


def responder(id_estudiante: int, id_cuestionario: int, respuestas: list[dict]) -> dict | None:
    """Puntua el cuestionario; +5 copas solo la primera vez (HUE08).

    Devuelve None si el cuestionario no existe o es de otro estudiante.
    """
    with database.transaccion() as conexion:
        cuestionario = cuestionario_repository.obtener(
            id_cuestionario, conexion, bloquear=True
        )
        if cuestionario is None or cuestionario["id_estudiante"] != id_estudiante:
            return None

        preguntas = cuestionario_repository.listar_preguntas(id_cuestionario, conexion)
        if not preguntas:
            raise ConflictoDeNegocio("Este cuestionario todavía no tiene preguntas")
        correctas = {
            p["id_pregunta"]: {o["id_opcion"] for o in p["opciones"] if o["es_correcta"]}
            for p in preguntas
        }
        validas = {
            p["id_pregunta"]: {o["id_opcion"] for o in p["opciones"]} for p in preguntas
        }

        elegidas: dict[int, int] = {}
        for respuesta in respuestas:
            id_pregunta = respuesta["id_pregunta"]
            if id_pregunta not in validas:
                raise ConflictoDeNegocio("La pregunta no pertenece a este cuestionario")
            if respuesta["id_opcion"] not in validas[id_pregunta]:
                raise ConflictoDeNegocio("La opcion no pertenece a esa pregunta")
            elegidas[id_pregunta] = respuesta["id_opcion"]

        # Una pregunta sin responder cuenta como incorrecta.
        aciertos = sum(
            1 for id_pregunta, id_opcion in elegidas.items()
            if id_opcion in correctas[id_pregunta]
        )

        primera_vez = int(cuestionario["intentos"]) == 0
        seguimiento_repository.registrar_resultado(
            id_cuestionario, int(cuestionario["intentos"]) + 1, aciertos, len(preguntas), conexion
        )
        copas = COPAS_POR_CUESTIONARIO if primera_vez else 0
        cuestionario_repository.sumar_intento(id_cuestionario, conexion)
        if copas:
            estudiante_repository.sumar_copas(id_estudiante, copas, conexion)
        estudiante_libro_repository.marcar_terminado(
            id_estudiante, cuestionario["id_libro"], conexion
        )

    estudiante = estudiante_repository.obtener_por_id(id_estudiante)
    return {
        "id_cuestionario": id_cuestionario,
        "id_libro": cuestionario["id_libro"],
        "aciertos": aciertos,
        "total": len(preguntas),
        "intentos": int(cuestionario["intentos"]) + 1,
        "copas_ganadas": copas,
        "copas_totales": int(estudiante["cantidad_copas"]) if estudiante else 0,
        **calificar(aciertos,len(preguntas)),
    }
