"""Repositorio de `estudiante_libro`: SOLO SQL puro parametrizado.

Una fila por (estudiante, libro) que NUNCA se borra (R4): guarda la descarga
('SI'/'NO' en `estado_descarga`), el avance de lectura y si lo termino.
"""

from __future__ import annotations

from repositories import database

_SELECT = """
    SELECT el.id_estudiante, el.id_libro, el.estado_descarga, el.fecha_descarga,
           el.fecha_eliminacion, el.paginas_leidas, el.terminado,
           el.fecha_terminado, el.pagina_actual, el.tiempo_lectura,
           el.fecha_ultima_lectura, el.estado,
           l.titulo, l.total_paginas, l.archivo_url
    FROM estudiante_libro el
    JOIN libro l ON l.id_libro = el.id_libro
"""


def obtener(id_estudiante: int, id_libro: int, conexion=None, bloquear: bool = False) -> dict | None:
    """Fila del estudiante con ese libro; `bloquear` usa SELECT ... FOR UPDATE."""
    sql = _SELECT + " WHERE el.id_estudiante = %s AND el.id_libro = %s"
    if bloquear:
        sql += " FOR UPDATE"
    return database.consultar_uno(sql, (id_estudiante, id_libro), conexion)


def contar_descargas_activas(id_estudiante: int, conexion=None) -> int:
    fila = database.consultar_uno(
        """
        SELECT COUNT(*) AS total
        FROM estudiante_libro
        WHERE id_estudiante = %s AND estado_descarga = 'SI' AND estado = 'AC'
        """,
        (id_estudiante,),
        conexion,
    )
    return int(fila["total"]) if fila else 0


def listar(id_estudiante: int, solo_descargados: bool = False) -> list[dict]:
    sql = _SELECT + " WHERE el.id_estudiante = %s AND el.estado = 'AC'"
    if solo_descargados:
        sql += " AND el.estado_descarga = 'SI'"
    sql += " ORDER BY el.fecha_descarga DESC, l.titulo ASC"
    return database.consultar(sql, (id_estudiante,))


def activar_descarga(id_estudiante: int, id_libro: int, conexion=None) -> None:
    """Crea la fila o reactiva la descarga conservando el avance (HUE17/18)."""
    database.ejecutar(
        """
        INSERT INTO estudiante_libro
            (id_estudiante, id_libro, estado_descarga, fecha_descarga, estado)
        VALUES (%s, %s, 'SI', NOW(), 'AC')
        ON DUPLICATE KEY UPDATE
            estado_descarga = 'SI',
            fecha_descarga = NOW(),
            fecha_eliminacion = NULL
        """,
        (id_estudiante, id_libro),
        conexion,
    )


def eliminar_descarga(id_estudiante: int, id_libro: int) -> bool:
    """Quita el libro del dispositivo SIN borrar la fila ni el avance (HUE18)."""
    afectadas, _ = database.ejecutar(
        """
        UPDATE estudiante_libro
        SET estado_descarga = 'NO', fecha_eliminacion = NOW()
        WHERE id_estudiante = %s AND id_libro = %s AND estado_descarga = 'SI'
        """,
        (id_estudiante, id_libro),
    )
    return afectadas > 0


def registrar_lectura(
    id_estudiante: int,
    id_libro: int,
    numero_pagina: int,
    segundos: int,
    pagina_nueva: bool,
    conexion=None,
) -> None:
    """Acumula tiempo y posicion; si la pagina es nueva sube `paginas_leidas`."""
    database.ejecutar(
        """
        UPDATE estudiante_libro
        SET pagina_actual = %s,
            tiempo_lectura = tiempo_lectura + %s,
            paginas_leidas = paginas_leidas + %s,
            fecha_ultima_lectura = NOW()
        WHERE id_estudiante = %s AND id_libro = %s
        """,
        (numero_pagina, segundos, 1 if pagina_nueva else 0, id_estudiante, id_libro),
        conexion,
    )


def marcar_terminado(id_estudiante: int, id_libro: int, conexion=None) -> None:
    """Marca el libro como terminado una sola vez (conserva la primera fecha)."""
    database.ejecutar(
        """
        UPDATE estudiante_libro
        SET terminado = 'SI', fecha_terminado = NOW()
        WHERE id_estudiante = %s AND id_libro = %s AND terminado <> 'SI'
        """,
        (id_estudiante, id_libro),
        conexion,
    )


def totales(id_estudiante: int) -> dict:
    """Agregados para estadisticas y copas (no dependen de la descarga, R4)."""
    fila = database.consultar_uno(
        """
        SELECT COALESCE(SUM(paginas_leidas), 0)  AS paginas_leidas,
               COALESCE(SUM(tiempo_lectura), 0)  AS segundos_totales,
               COALESCE(SUM(terminado = 'SI'), 0) AS libros_terminados
        FROM estudiante_libro
        WHERE id_estudiante = %s
        """,
        (id_estudiante,),
    )
    return {
        "paginas_leidas": int(fila["paginas_leidas"]) if fila else 0,
        "segundos_totales": int(fila["segundos_totales"]) if fila else 0,
        "libros_terminados": int(fila["libros_terminados"]) if fila else 0,
    }
