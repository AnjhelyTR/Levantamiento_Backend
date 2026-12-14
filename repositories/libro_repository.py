"""Repositorio de `libro` (HUE02/03): SOLO SQL puro parametrizado.

El autor llega via `autor_libro` y la categoria via `categoria`. Cada fila
incluye ademas el estado del libro para el estudiante (`estudiante_libro`).
"""

from __future__ import annotations

from repositories import database

_SELECT = """
    SELECT l.id_libro, l.titulo, l.descripcion, l.edad_recomendada, l.estado,
           l.id_categoria, c.nombre AS categoria, l.fecha_publicacion,
           l.total_paginas, l.archivo_url,
           (SELECT GROUP_CONCAT(CONCAT_WS(' ', a.nombres, a.apellidos)
                                ORDER BY a.apellidos, a.nombres SEPARATOR ', ')
              FROM autor_libro al
              JOIN autor a ON a.id_autor = al.id_autor
             WHERE al.id_libro = l.id_libro
               AND al.estado = 'AC' AND a.estado = 'AC') AS autor,
           COALESCE(el.estado_descarga, 'NO') AS estado_descarga,
           COALESCE(el.terminado, 'NO')       AS terminado,
           COALESCE(el.paginas_leidas, 0)     AS paginas_leidas,
           COALESCE(el.pagina_actual, 1)      AS pagina_actual
    FROM libro l
    JOIN categoria c ON c.id_categoria = l.id_categoria
    LEFT JOIN estudiante_libro el
           ON el.id_libro = l.id_libro AND el.id_estudiante = %s
    WHERE l.estado = 'AC'
"""


def listar(
    id_estudiante: int,
    id_categoria: int | None = None,
    edad: int | None = None,
    buscar: str | None = None,
    solo_no_descargados: bool = False,
) -> list[dict]:
    """Libros activos, filtrables por categoria, edad recomendada y texto.

    Con `solo_no_descargados` se omiten los que el estudiante ya tiene
    descargados (HUE17): esos se ven en "Mis libros".
    """
    sql = _SELECT
    parametros: list = [id_estudiante]
    if solo_no_descargados:
        sql += " AND COALESCE(el.estado_descarga, 'NO') <> 'SI'"
    if id_categoria is not None:
        sql += " AND l.id_categoria = %s"
        parametros.append(id_categoria)
    if edad is not None:
        sql += " AND l.edad_recomendada <= %s"
        parametros.append(edad)
    if buscar:
        patron = f"%{buscar}%"
        sql += """
            AND (l.titulo LIKE %s OR c.nombre LIKE %s OR EXISTS (
                SELECT 1
                  FROM autor_libro al2
                  JOIN autor a2 ON a2.id_autor = al2.id_autor
                 WHERE al2.id_libro = l.id_libro
                   AND CONCAT_WS(' ', a2.nombres, a2.apellidos) LIKE %s))
        """
        parametros.extend([patron, patron, patron])
    sql += " ORDER BY c.nombre ASC, l.edad_recomendada ASC, l.titulo ASC"
    return database.consultar(sql, tuple(parametros))


def listar_por_categoria(id_categoria: int) -> list[dict]:
    """Libros activos de una categoria para el docente, por titulo.

    Mismo SELECT del catalogo pero sin estudiante_libro (no hay estudiante) y
    sin filtro de edad. Incluye los libros de cualquier docente.
    """
    return database.consultar(
        """
        SELECT l.id_libro, l.titulo, l.descripcion, l.edad_recomendada, l.estado,
               l.id_categoria, c.nombre AS categoria, l.fecha_publicacion,
               l.total_paginas, l.archivo_url,
               (SELECT GROUP_CONCAT(CONCAT_WS(' ', a.nombres, a.apellidos)
                                    ORDER BY a.apellidos, a.nombres SEPARATOR ', ')
                  FROM autor_libro al
                  JOIN autor a ON a.id_autor = al.id_autor
                 WHERE al.id_libro = l.id_libro
                   AND al.estado = 'AC' AND a.estado = 'AC') AS autor
        FROM libro l
        JOIN categoria c ON c.id_categoria = l.id_categoria
        WHERE l.estado = 'AC' AND l.id_categoria = %s
        ORDER BY l.titulo ASC
        """,
        (id_categoria,),
    )


def obtener(id_estudiante: int, id_libro: int) -> dict | None:
    """Libro activo con su estado para el estudiante, o None."""
    return database.consultar_uno(
        _SELECT + " AND l.id_libro = %s", (id_estudiante, id_libro)
    )


def crear(datos: dict, conexion=None) -> int:
    """Inserta un libro registrado por el docente y devuelve su id."""
    _, id_libro = database.ejecutar(
        """
        INSERT INTO libro
            (titulo, descripcion, edad_recomendada, estado, id_categoria,
             fecha_publicacion, total_paginas, archivo_url)
        VALUES (%s, %s, %s, 'AC', %s, %s, %s, %s)
        """,
        (
            datos["titulo"],
            datos.get("descripcion"),
            datos["edad_recomendada"],
            datos["id_categoria"],
            datos.get("fecha_publicacion"),
            datos["total_paginas"],
            datos["archivo_url"],
        ),
        conexion,
    )
    return id_libro
