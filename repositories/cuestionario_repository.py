"""Repositorio de `cuestionario`, `pregunta` y `opcion`: SOLO SQL puro.

Hay un cuestionario por (estudiante, libro); `intentos` cuenta cuantas veces
lo completo. La fila nunca se borra, asi que las 5 copas no se repiten.
"""

from __future__ import annotations

from repositories import database

_SELECT = """
    SELECT c.id_cuestionario, c.id_estudiante, c.id_libro, c.titulo,
           c.intentos, c.estado
    FROM cuestionario c
"""


def obtener(id_cuestionario: int, conexion=None, bloquear: bool = False) -> dict | None:
    sql = _SELECT + " WHERE c.id_cuestionario = %s AND c.estado = 'AC'"
    if bloquear:
        sql += " FOR UPDATE"
    return database.consultar_uno(sql, (id_cuestionario,), conexion)


def obtener_por_libro(id_estudiante: int, id_libro: int, conexion=None) -> dict | None:
    return database.consultar_uno(
        _SELECT
        + " WHERE c.id_estudiante = %s AND c.id_libro = %s AND c.estado = 'AC'"
        + " ORDER BY c.id_cuestionario ASC LIMIT 1",
        (id_estudiante, id_libro),
        conexion,
    )


def crear(id_estudiante: int, id_libro: int, titulo: str, preguntas: list[dict], conexion) -> int:
    """Inserta el cuestionario del estudiante con sus preguntas y opciones."""
    _, id_cuestionario = database.ejecutar(
        """
        INSERT INTO cuestionario (id_estudiante, id_libro, titulo, intentos, estado)
        VALUES (%s, %s, %s, 0, 'AC')
        """,
        (id_estudiante, id_libro, titulo),
        conexion,
    )
    for orden, pregunta in enumerate(preguntas, start=1):
        _, id_pregunta = database.ejecutar(
            """
            INSERT INTO pregunta (id_cuestionario, enunciado, orden, estado)
            VALUES (%s, %s, %s, 'AC')
            """,
            (id_cuestionario, pregunta["enunciado"], orden),
            conexion,
        )
        for opcion in pregunta["opciones"]:
            database.ejecutar(
                """
                INSERT INTO opcion (id_pregunta, texto, es_correcta, estado)
                VALUES (%s, %s, %s, 'AC')
                """,
                (id_pregunta, opcion["texto"], 1 if opcion.get("es_correcta") else 0),
                conexion,
            )
    return id_cuestionario


def listar_preguntas(id_cuestionario: int, conexion=None) -> list[dict]:
    """Preguntas activas en orden, cada una con sus opciones (con es_correcta)."""
    preguntas = database.consultar(
        """
        SELECT id_pregunta, enunciado, orden
        FROM pregunta
        WHERE id_cuestionario = %s AND estado = 'AC'
        ORDER BY orden ASC, id_pregunta ASC
        """,
        (id_cuestionario,),
        conexion,
    )
    opciones = database.consultar(
        """
        SELECT o.id_opcion, o.id_pregunta, o.texto, o.es_correcta
        FROM opcion o
        JOIN pregunta p ON p.id_pregunta = o.id_pregunta
        WHERE p.id_cuestionario = %s AND o.estado = 'AC' AND p.estado = 'AC'
        ORDER BY o.id_opcion ASC
        """,
        (id_cuestionario,),
        conexion,
    )
    por_pregunta: dict[int, list[dict]] = {}
    for opcion in opciones:
        por_pregunta.setdefault(opcion["id_pregunta"], []).append(opcion)
    for pregunta in preguntas:
        pregunta["opciones"] = por_pregunta.get(pregunta["id_pregunta"], [])
    return preguntas


def sumar_intento(id_cuestionario: int, conexion=None) -> None:
    database.ejecutar(
        "UPDATE cuestionario SET intentos = intentos + 1 WHERE id_cuestionario = %s",
        (id_cuestionario,),
        conexion,
    )


def contar_completados(id_estudiante: int) -> int:
    """Cuestionarios completados al menos una vez (cada uno dio 5 copas)."""
    fila = database.consultar_uno(
        """
        SELECT COUNT(*) AS total
        FROM cuestionario
        WHERE id_estudiante = %s AND intentos > 0
        """,
        (id_estudiante,),
    )
    return int(fila["total"]) if fila else 0


def listar_por_estudiante(id_estudiante: int) -> list[dict]:
    return database.consultar(
        """
        SELECT c.id_cuestionario, c.id_libro, l.titulo AS libro, c.titulo, c.intentos
        FROM cuestionario c
        JOIN libro l ON l.id_libro = c.id_libro
        WHERE c.id_estudiante = %s AND c.estado = 'AC'
        ORDER BY c.id_cuestionario ASC
        """,
        (id_estudiante,),
    )
