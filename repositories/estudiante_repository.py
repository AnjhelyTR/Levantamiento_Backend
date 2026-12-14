"""Repositorio de `estudiante`: SOLO SQL puro parametrizado."""

from __future__ import annotations

from repositories import database

# Nunca incluye `clave`: el hash solo sale por obtener_para_login().
_SELECT = """
    SELECT e.id_estudiante, e.dni, e.nombres, e.apellidos, e.fecha_nacimiento,
           e.cantidad_copas, e.estado, e.id_docente, e.id_grado,
           g.nombres AS grado
    FROM estudiante e
    JOIN grado g ON g.id_grado = e.id_grado
"""

# Columnas que actualizar() puede nombrar (los identificadores no se
# parametrizan en MySQL; los valores siempre van con %s).
_COLUMNAS_EDITABLES = (
    "nombres",
    "apellidos",
    "fecha_nacimiento",
    "clave",
    "estado",
    "id_grado",
    "id_docente",
)


def listar(id_docente: int, estado: str | None = None) -> list[dict]:
    """Estudiantes vinculados al docente (WHERE id_docente = %s)."""
    sql = _SELECT + " WHERE e.id_docente = %s"
    parametros: list = [id_docente]
    if estado is not None:
        sql += " AND e.estado = %s"
        parametros.append(estado)
    sql += " ORDER BY e.apellidos ASC, e.nombres ASC"
    return database.consultar(sql, tuple(parametros))


def vincular_docente(dni: str, id_docente: int) -> bool:
    """Vincula al docente solo si el estudiante aun no tiene docente."""
    afectadas, _ = database.ejecutar(
        """
        UPDATE estudiante
        SET id_docente = %s
        WHERE dni = %s AND id_docente IS NULL
        """,
        (id_docente, dni),
    )
    return afectadas > 0


def obtener_por_id(id_estudiante: int, conexion=None) -> dict | None:
    return database.consultar_uno(
        _SELECT + " WHERE e.id_estudiante = %s", (id_estudiante,), conexion
    )


def bloquear(id_estudiante: int, conexion) -> None:
    """Bloquea la fila del estudiante hasta el fin de la transaccion."""
    database.consultar_uno(
        "SELECT id_estudiante FROM estudiante WHERE id_estudiante = %s FOR UPDATE",
        (id_estudiante,),
        conexion,
    )


def obtener_para_login(dni: str) -> dict | None:
    """Fila con el hash de `clave` para verificar credenciales."""
    return database.consultar_uno(
        """
        SELECT id_estudiante, dni, nombres, apellidos, clave, estado
        FROM estudiante
        WHERE dni = %s
        """,
        (dni,),
    )


def existe_dni(dni: str) -> bool:
    fila = database.consultar_uno(
        "SELECT 1 AS existe FROM estudiante WHERE dni = %s", (dni,)
    )
    return fila is not None


def obtener_por_dni(dni: str, conexion=None, bloquear: bool = False) -> dict | None:
    """Fila por DNI (sin la clave); `bloquear` usa SELECT ... FOR UPDATE."""
    sql = """
        SELECT id_estudiante, dni, nombres, apellidos, estado, id_docente, id_grado
        FROM estudiante
        WHERE dni = %s
    """
    if bloquear:
        sql += " FOR UPDATE"
    return database.consultar_uno(sql, (dni,), conexion)


def actualizar_datos_importados(
    id_estudiante: int, nombres: str, apellidos: str, id_grado: int, conexion=None
) -> None:
    """Reimportacion del mismo docente: solo nombres, apellidos y grado."""
    database.ejecutar(
        """
        UPDATE estudiante
        SET nombres = %s, apellidos = %s, id_grado = %s
        WHERE id_estudiante = %s
        """,
        (nombres, apellidos, id_grado, id_estudiante),
        conexion,
    )


def completar_registro(id_estudiante: int, clave_hash: str, fecha_nacimiento) -> bool:
    """Pone la clave a un estudiante importado (clave vacia) al registrarse.

    El `AND clave = ''` evita pisar una cuenta que otro registro ya completo.
    """
    afectadas, _ = database.ejecutar(
        """
        UPDATE estudiante
        SET clave = %s, fecha_nacimiento = COALESCE(%s, fecha_nacimiento)
        WHERE id_estudiante = %s AND clave = ''
        """,
        (clave_hash, fecha_nacimiento, id_estudiante),
    )
    return afectadas > 0


def crear(datos: dict, conexion=None) -> dict:
    _, id_estudiante = database.ejecutar(
        """
        INSERT INTO estudiante
            (dni, nombres, apellidos, fecha_nacimiento, clave, cantidad_copas,
             estado, id_docente, id_grado)
        VALUES (%s, %s, %s, %s, %s, 0, 'AC', %s, %s)
        """,
        (
            datos["dni"],
            datos["nombres"],
            datos["apellidos"],
            datos.get("fecha_nacimiento"),
            datos["clave"],
            datos.get("id_docente"),
            datos["id_grado"],
        ),
        conexion,
    )
    return obtener_por_id(id_estudiante, conexion)


def actualizar(id_estudiante: int, cambios: dict) -> dict | None:
    columnas = [c for c in _COLUMNAS_EDITABLES if c in cambios]
    if columnas:
        asignaciones = ", ".join(f"{c} = %s" for c in columnas)
        database.ejecutar(
            f"UPDATE estudiante SET {asignaciones} WHERE id_estudiante = %s",
            (*[cambios[c] for c in columnas], id_estudiante),
        )
    return obtener_por_id(id_estudiante)


def sumar_copas(id_estudiante: int, cantidad: int, conexion=None) -> None:
    """Suma copas ganadas (lectura / cuestionario)."""
    database.ejecutar(
        "UPDATE estudiante SET cantidad_copas = cantidad_copas + %s WHERE id_estudiante = %s",
        (cantidad, id_estudiante),
        conexion,
    )


def descontar_copas(id_estudiante: int, cantidad: int, conexion=None) -> bool:
    """Descuenta copas solo si el saldo alcanza (una sola sentencia atomica)."""
    afectadas, _ = database.ejecutar(
        """
        UPDATE estudiante
        SET cantidad_copas = cantidad_copas - %s
        WHERE id_estudiante = %s AND cantidad_copas >= %s
        """,
        (cantidad, id_estudiante, cantidad),
        conexion,
    )
    return afectadas > 0
