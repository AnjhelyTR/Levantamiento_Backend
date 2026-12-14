"""Semillas del catalogo (solo con DB_SEED=true; por defecto esta en false).

Son idempotentes: cada tabla solo se siembra si esta vacia, asi que reiniciar
el servidor nunca duplica datos. No crean tablas ni usuarios: solo datos de
catalogo (grado, tipo_texto, categoria, autor, libro, autor_libro, juego).
Los valores NUNCA se interpolan en el SQL: siempre via %s.
"""

from __future__ import annotations

from repositories import database

_GRADOS = (
    ("1.º grado", "Primaria"),
    ("2.º grado", "Primaria"),
    ("3.º grado", "Primaria"),
    ("4.º grado", "Primaria"),
    ("5.º grado", "Primaria"),
    ("6.º grado", "Primaria"),
)

# tipo_texto -> categorias
_TIPOS_TEXTO = (
    ("Narrativo", "Textos que cuentan una historia.", (
        ("Cuentos", "Cuentos clásicos y tradicionales."),
        ("Fantasía", "Historias con magia e imaginación."),
        ("Aventura", "Historias de retos y valentía."),
    )),
    ("Expositivo", "Textos que explican un tema.", (
        ("Ciencia", "Cómo funciona la naturaleza."),
    )),
)

_AUTORES = ("Cuento tradicional", "Equipo Booki")

# titulo, descripcion, edad_recomendada, categoria, autor, archivo_url
_LIBROS = (
    ("El patito feo", "Un patito diferente aprende a quererse tal como es.",
     6, "Cuentos", "Cuento tradicional", "libro/el-patito-feo.json"),
    ("Los tres cerditos", "El esfuerzo y el trabajo dan mejores resultados que la pereza.",
     6, "Aventura", "Cuento tradicional", "libro/los-tres-cerditos.json"),
    ("La semilla mágica",
     "Una niña planta una semilla que nadie sabe de dónde vino y algo maravilloso sucede.",
     7, "Fantasía", "Equipo Booki", "libro/la-semilla-magica.json"),
    ("El viaje de una gota de agua",
     "Una gota de agua recorre el mundo y aprende cómo funciona el agua en la naturaleza.",
     8, "Ciencia", "Equipo Booki", "libro/el-viaje-de-una-gota-de-agua.json"),
)

_TOTAL_PAGINAS = 5

# Juegos con costo en copas POR PARTIDA (HUE10/11).
_JUEGOS = (("Rompecabezas", 5), ("Memoria", 8), ("Adivina la palabra", 10))


def _vacia(cursor, sql_conteo: str) -> bool:
    cursor.execute(sql_conteo)
    return int(cursor.fetchone()["total"]) == 0


def _sembrar_grados(cursor) -> None:
    if not _vacia(cursor, "SELECT COUNT(*) AS total FROM grado"):
        return
    cursor.executemany(
        "INSERT INTO grado (nombres, nivel, estado) VALUES (%s, %s, 'AC')", _GRADOS
    )


def _sembrar_juegos(cursor) -> None:
    if not _vacia(cursor, "SELECT COUNT(*) AS total FROM juego"):
        return
    cursor.executemany(
        "INSERT INTO juego (nombre, costo_copas, estado) VALUES (%s, %s, 'AC')", _JUEGOS
    )


def _sembrar_catalogo(cursor) -> None:
    if not _vacia(cursor, "SELECT COUNT(*) AS total FROM libro"):
        return

    categorias: dict[str, int] = {}
    if _vacia(cursor, "SELECT COUNT(*) AS total FROM tipo_texto"):
        for nombres, descripcion, lista in _TIPOS_TEXTO:
            cursor.execute(
                "INSERT INTO tipo_texto (nombres, descripcion, estado) VALUES (%s, %s, 'AC')",
                (nombres, descripcion),
            )
            id_tipo_texto = cursor.lastrowid
            for nombre, detalle in lista:
                cursor.execute(
                    """
                    INSERT INTO categoria (nombre, descripcion, estado, id_tipo_texto)
                    VALUES (%s, %s, 'AC', %s)
                    """,
                    (nombre, detalle, id_tipo_texto),
                )
    cursor.execute("SELECT id_categoria, nombre FROM categoria")
    for fila in cursor.fetchall():
        categorias[fila["nombre"]] = fila["id_categoria"]

    autores: dict[str, int] = {}
    if _vacia(cursor, "SELECT COUNT(*) AS total FROM autor"):
        for nombres in _AUTORES:
            cursor.execute(
                "INSERT INTO autor (nombres, apellidos, estado) VALUES (%s, NULL, 'AC')",
                (nombres,),
            )
    cursor.execute("SELECT id_autor, nombres FROM autor")
    for fila in cursor.fetchall():
        autores[fila["nombres"]] = fila["id_autor"]

    for titulo, descripcion, edad, categoria, autor, archivo_url in _LIBROS:
        if categoria not in categorias:
            continue
        cursor.execute(
            """
            INSERT INTO libro
                (titulo, descripcion, edad_recomendada, estado, id_categoria,
                 total_paginas, archivo_url)
            VALUES (%s, %s, %s, 'AC', %s, %s, %s)
            """,
            (titulo, descripcion, edad, categorias[categoria], _TOTAL_PAGINAS, archivo_url),
        )
        id_libro = cursor.lastrowid
        if autor in autores:
            cursor.execute(
                "INSERT INTO autor_libro (id_autor, id_libro, estado) VALUES (%s, %s, 'AC')",
                (autores[autor], id_libro),
            )


def sembrar() -> None:
    """Siembra el catalogo en una sola transaccion."""
    with database.transaccion() as conexion:
        with conexion.cursor() as cursor:
            _sembrar_grados(cursor)
            _sembrar_juegos(cursor)
            _sembrar_catalogo(cursor)
