"""Repositorio de `docente`: SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database

# Nunca incluye `contrasena`: el hash solo sale por obtener_para_login().
_SELECT = """
    SELECT id_docente, nombres, apellidos, correo, estado, id_institucion
    FROM docente
"""


def listar(estado: str | None = None) -> list[dict]:
    """Docentes ordenados por apellidos y nombres (sin `contrasena`)."""
    if estado is None:
        return database.consultar(_SELECT + " ORDER BY apellidos, nombres")
    return database.consultar(
        _SELECT + " WHERE estado = %s ORDER BY apellidos, nombres", (estado,)
    )


def obtener_por_id(id_docente: int) -> dict | None:
    return database.consultar_uno(_SELECT + " WHERE id_docente = %s", (id_docente,))


def obtener_por_correo(correo: str) -> dict | None:
    """Id y correo del docente con ese correo (detecta duplicados al editar)."""
    return database.consultar_uno(
        "SELECT id_docente, correo FROM docente WHERE correo = %s", (correo,)
    )


def existe_institucion(id_institucion: int) -> bool:
    fila = database.consultar_uno(
        "SELECT 1 AS existe FROM institucion_educativa WHERE id_institucion = %s",
        (id_institucion,),
    )
    return fila is not None


def contar_estudiantes(id_docente: int) -> int:
    fila = database.consultar_uno(
        "SELECT COUNT(*) AS total FROM estudiante WHERE id_docente = %s",
        (id_docente,),
    )
    return int(fila["total"]) if fila else 0


def obtener_para_login(correo: str) -> dict | None:
    return database.consultar_uno(
        """
        SELECT id_docente, nombres, apellidos, correo, contrasena, estado
        FROM docente
        WHERE correo = %s
        """,
        (correo,),
    )


def existe_correo(correo: str) -> bool:
    fila = database.consultar_uno(
        "SELECT 1 AS existe FROM docente WHERE correo = %s", (correo,)
    )
    return fila is not None


def crear(datos: dict) -> dict:
    _, id_docente = database.ejecutar(
        """
        INSERT INTO docente (nombres, apellidos, correo, contrasena, estado, id_institucion)
        VALUES (%s, %s, %s, %s, 'AC', %s)
        """,
        (
            datos["nombres"],
            datos["apellidos"],
            datos["correo"],
            datos["contrasena"],
            datos.get("id_institucion"),
        ),
    )
    return obtener_por_id(id_docente)


# Columnas editables: lista blanca para armar el UPDATE sin concatenar datos
# del usuario (los valores siempre viajan como parametros %s).
_COLUMNAS_EDITABLES = (
    "nombres",
    "apellidos",
    "correo",
    "contrasena",
    "estado",
    "id_institucion",
)


def actualizar(id_docente: int, datos: dict) -> dict | None:
    """Actualiza solo las columnas presentes en `datos` (la clave se conserva)."""
    columnas = [c for c in _COLUMNAS_EDITABLES if c in datos]
    if columnas:
        asignaciones = ", ".join(f"{c} = %s" for c in columnas)
        database.ejecutar(
            f"UPDATE docente SET {asignaciones} WHERE id_docente = %s",
            tuple(datos[c] for c in columnas) + (id_docente,),
        )
    return obtener_por_id(id_docente)


def eliminar(id_docente: int) -> bool:
    afectadas, _ = database.ejecutar(
        "DELETE FROM docente WHERE id_docente = %s", (id_docente,)
    )
    return afectadas > 0
