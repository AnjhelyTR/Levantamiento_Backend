"""Repositorio de `juego` y `estudiante_juego` (HUE10/11): SOLO SQL puro."""

from __future__ import annotations

from repositories import database


def listar_con_progreso(id_estudiante: int) -> list[dict]:
    """Juegos activos con lo que el estudiante ha jugado y gastado en cada uno."""
    return database.consultar(
        """
        SELECT j.id_juego, j.nombre, j.costo_copas, j.estado,
               COALESCE(ej.veces_jugadas, 0)  AS veces_jugadas,
               COALESCE(ej.copas_gastadas, 0) AS copas_gastadas,
               ej.fecha_ultima_partida
        FROM juego j
        LEFT JOIN estudiante_juego ej
               ON ej.id_juego = j.id_juego AND ej.id_estudiante = %s
        WHERE j.estado = 'AC'
        ORDER BY j.costo_copas ASC, j.nombre ASC
        """,
        (id_estudiante,),
    )


def obtener_activo(id_juego: int, conexion=None) -> dict | None:
    return database.consultar_uno(
        """
        SELECT id_juego, nombre, costo_copas, estado
        FROM juego
        WHERE id_juego = %s AND estado = 'AC'
        """,
        (id_juego,),
        conexion,
    )


def registrar_partida(id_estudiante: int, id_juego: int, costo: int, conexion=None) -> None:
    """Suma una partida y su costo en la fila unica (estudiante, juego)."""
    database.ejecutar(
        """
        INSERT INTO estudiante_juego
            (id_estudiante, id_juego, veces_jugadas, copas_gastadas,
             fecha_ultima_partida, estado)
        VALUES (%s, %s, 1, %s, NOW(), 'AC')
        ON DUPLICATE KEY UPDATE
            veces_jugadas = veces_jugadas + 1,
            copas_gastadas = copas_gastadas + %s,
            fecha_ultima_partida = NOW()
        """,
        (id_estudiante, id_juego, costo, costo),
        conexion,
    )


def obtener_progreso(id_estudiante: int, id_juego: int, conexion=None) -> dict | None:
    return database.consultar_uno(
        """
        SELECT id_estudiante, id_juego, veces_jugadas, copas_gastadas,
               fecha_ultima_partida
        FROM estudiante_juego
        WHERE id_estudiante = %s AND id_juego = %s
        """,
        (id_estudiante, id_juego),
        conexion,
    )


def totales(id_estudiante: int) -> dict:
    fila = database.consultar_uno(
        """
        SELECT COALESCE(SUM(veces_jugadas), 0)  AS partidas_jugadas,
               COALESCE(SUM(copas_gastadas), 0) AS copas_gastadas
        FROM estudiante_juego
        WHERE id_estudiante = %s
        """,
        (id_estudiante,),
    )
    return {
        "partidas_jugadas": int(fila["partidas_jugadas"]) if fila else 0,
        "copas_gastadas": int(fila["copas_gastadas"]) if fila else 0,
    }


def listar_por_estudiante(id_estudiante: int) -> list[dict]:
    return database.consultar(
        """
        SELECT ej.id_juego, j.nombre, ej.veces_jugadas, ej.copas_gastadas,
               ej.fecha_ultima_partida
        FROM estudiante_juego ej
        JOIN juego j ON j.id_juego = ej.id_juego
        WHERE ej.id_estudiante = %s
        ORDER BY ej.fecha_ultima_partida DESC
        """,
        (id_estudiante,),
    )
