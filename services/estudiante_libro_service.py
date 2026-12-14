"""Reglas de negocio de `estudiante_libro`: descargas y lectura.

Descargas (HUE13-19): maximo 10 libros descargados por estudiante. Eliminar
un libro solo cambia `estado_descarga` y registra `fecha_eliminacion`: la
fila, el avance y las copas se conservan (anti re-farmeo, HUE18).

Lectura (HUE05): 1 copa por cada pagina NUEVA en la que el estudiante
permanece al menos 120 s. `paginas_leidas` es el tope de paginas ya premiadas:
solo da copa la pagina siguiente a ese tope, asi que una pagina nunca se
premia dos veces, ni siquiera tras eliminar y volver a descargar el libro.
"""

from __future__ import annotations

from repositories import (
    archivo_libro_repository,
    database,
    estudiante_libro_repository,
    estudiante_repository,
    libro_repository,
)
from schemas.estudiante_libro import LecturaCreate
from services import cuestionario_service
from services.excepciones import ConflictoDeNegocio

LIMITE_DESCARGAS = 10
SEGUNDOS_MIN_PAGINA = 120  # 2 minutos en la pagina para ganar la copa
COPAS_POR_PAGINA = 1


def listar_descargas(id_estudiante: int) -> dict:
    """Libros descargados + contador tipo "7 de 10" (HUE13)."""
    libros = estudiante_libro_repository.listar(id_estudiante, solo_descargados=True)
    return {
        "libros": libros,
        "descargas_activas": len(libros),
        "limite_descargas": LIMITE_DESCARGAS,
    }


def descargar(id_estudiante: int, id_libro: int) -> dict | None:
    """Descarga un libro si hay cupo (HUE16/17/19); None si el libro no existe."""
    if libro_repository.obtener(id_estudiante, id_libro) is None:
        return None

    with database.transaccion() as conexion:
        # Bloquea al estudiante para que dos descargas a la vez no pasen de 10.
        estudiante_repository.bloquear(id_estudiante, conexion)
        fila = estudiante_libro_repository.obtener(id_estudiante, id_libro, conexion)
        if fila is not None and fila["estado_descarga"] == "SI":
            raise ConflictoDeNegocio("Ya tienes este libro descargado")
        activas = estudiante_libro_repository.contar_descargas_activas(
            id_estudiante, conexion
        )
        if activas >= LIMITE_DESCARGAS:
            raise ConflictoDeNegocio(
                f"Ya tienes {LIMITE_DESCARGAS} libros descargados. "
                "Elimina uno para descargar otro."
            )
        estudiante_libro_repository.activar_descarga(id_estudiante, id_libro, conexion)

    return estudiante_libro_repository.obtener(id_estudiante, id_libro)


def eliminar(id_estudiante: int, id_libro: int) -> bool:
    """Quita el libro descargado sin tocar avance ni copas (HUE15/18)."""
    return estudiante_libro_repository.eliminar_descarga(id_estudiante, id_libro)


def contenido(id_estudiante: int, id_libro: int) -> dict | None:
    """Paginas del libro para leerlo sin conexion (HUE04); requiere descarga."""
    libro = libro_repository.obtener(id_estudiante, id_libro)
    if libro is None:
        return None
    if libro["estado_descarga"] != "SI":
        raise ConflictoDeNegocio("Descarga el libro para poder leerlo")

    if archivo_libro_repository.es_pdf(libro.get("archivo_url")):
        # El PDF no se guarda en el dispositivo: el lector pide cada pagina
        # como imagen a /api/libro/{id}/pagina/{n} y la muestra desde memoria.
        if archivo_libro_repository.ruta_pdf(libro.get("archivo_url")) is None:
            raise ValueError("Este libro todavia no tiene contenido disponible")
        return {
            "id_libro": libro["id_libro"],
            "titulo": libro["titulo"],
            "autor": libro.get("autor"),
            "categoria": libro["categoria"],
            "total_paginas": int(libro["total_paginas"]),
            "formato": "pdf",
            "paginas": [],
        }

    archivo = archivo_libro_repository.leer(libro.get("archivo_url"))
    paginas = archivo.get("paginas") if archivo else None
    if not isinstance(paginas, list) or not paginas:
        raise ValueError("Este libro todavia no tiene contenido disponible")

    return {
        "id_libro": libro["id_libro"],
        "titulo": libro["titulo"],
        "autor": libro.get("autor"),
        "categoria": libro["categoria"],
        "total_paginas": len(paginas),
        "formato": "texto",
        "paginas": [
            {"numero_pagina": numero, "contenido": str(texto)}
            for numero, texto in enumerate(paginas, start=1)
        ],
    }


def pagina_pdf(id_estudiante: int, id_libro: int, numero: int) -> bytes | None:
    """Pagina de un libro PDF descargado, como PNG; None si no existe."""
    libro = libro_repository.obtener(id_estudiante, id_libro)
    if libro is None or not archivo_libro_repository.es_pdf(libro.get("archivo_url")):
        return None
    if libro["estado_descarga"] != "SI":
        raise ConflictoDeNegocio("Descarga el libro para poder leerlo")
    return archivo_libro_repository.pagina_pdf_png(libro["archivo_url"], numero)


def registrar_lectura(id_estudiante: int, id_libro: int, payload: LecturaCreate) -> dict:
    """Registra el tiempo en una pagina y premia la pagina nueva (HUE05)."""
    with database.transaccion() as conexion:
        fila = estudiante_libro_repository.obtener(
            id_estudiante, id_libro, conexion, bloquear=True
        )
        if fila is None or fila["estado_descarga"] != "SI":
            raise ConflictoDeNegocio("Descarga el libro antes de registrar tu lectura")
        if payload.numero_pagina > int(fila["total_paginas"]):
            raise ValueError("La pagina indicada no existe en este libro")

        pagina_nueva = (
            payload.numero_pagina == int(fila["paginas_leidas"]) + 1
            and payload.segundos >= SEGUNDOS_MIN_PAGINA
        )
        estudiante_libro_repository.registrar_lectura(
            id_estudiante,
            id_libro,
            payload.numero_pagina,
            payload.segundos,
            pagina_nueva,
            conexion,
        )
        copas = COPAS_POR_PAGINA if pagina_nueva else 0
        if copas:
            estudiante_repository.sumar_copas(id_estudiante, copas, conexion)

        # HUE06: al llegar a la ultima pagina queda disponible el cuestionario.
        if payload.numero_pagina == int(fila["total_paginas"]):
            cuestionario_service.crear_si_falta(
                id_estudiante, id_libro, fila.get("archivo_url"), conexion
            )

    estudiante = estudiante_repository.obtener_por_id(id_estudiante)
    return {
        "id_libro": id_libro,
        "numero_pagina": payload.numero_pagina,
        "copas_ganadas": copas,
        "copas_totales": int(estudiante["cantidad_copas"]) if estudiante else 0,
        "paginas_leidas": int(fila["paginas_leidas"]) + (1 if pagina_nueva else 0),
        "pagina_actual": payload.numero_pagina,
        "tiempo_lectura": int(fila["tiempo_lectura"]) + payload.segundos,
        "cuestionario_disponible": cuestionario_service.existe(id_estudiante, id_libro),
    }
