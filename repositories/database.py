"""Conexion a MySQL con SQL puro (PROHIBIDO usar ORM).

Lee la configuracion de backend/.env. Las 16 tablas del diagrama (mas la
tabla tecnica `sesion`) ya existen en la base `booki`: este modulo NO crea ni
altera tablas (el DDL de referencia esta en backend/sql/esquema_booki.sql).

    get_connection() -> conexion con cursor de diccionarios
    transaccion()    -> conexion que hace commit / rollback / close sola
    consultar(), consultar_uno(), ejecutar() -> ayudas para los repositories
    ping()           -> True/False si la BD responde
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

# backend/.env es el punto de verdad de la comunicacion con la base de datos.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


def _nombre_base_de_datos() -> str:
    nombre = os.getenv("DB_NAME", "booki").strip()
    if not nombre or not all(c.isalnum() or c == "_" for c in nombre):
        raise ValueError(f"DB_NAME invalido: {nombre!r}")
    return nombre


def _config_bd() -> dict:
    """Configuracion compartida (no incluye el nombre de la BD)."""
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "charset": os.getenv("DB_CHARSET", "utf8mb4"),
        "autocommit": os.getenv("DB_AUTOCOMMIT", "false").lower() in {"1", "true", "yes"},
        "connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "10")),
        "cursorclass": DictCursor,
    }


def get_connection() -> pymysql.connections.Connection:
    """Abre una conexion apuntando a la BD definida en .env."""
    return pymysql.connect(**_config_bd(), database=_nombre_base_de_datos())


@contextmanager
def transaccion():
    """Conexion para varias escrituras: commit al salir, rollback si algo falla."""
    conexion = get_connection()
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def consultar(sql: str, parametros: tuple = (), conexion=None) -> list[dict]:
    """Ejecuta un SELECT y devuelve todas las filas."""
    if conexion is not None:
        with conexion.cursor() as cursor:
            cursor.execute(sql, parametros)
            return list(cursor.fetchall())
    with get_connection() as propia:
        with propia.cursor() as cursor:
            cursor.execute(sql, parametros)
            return list(cursor.fetchall())


def consultar_uno(sql: str, parametros: tuple = (), conexion=None) -> dict | None:
    """Ejecuta un SELECT y devuelve la primera fila o None."""
    if conexion is not None:
        with conexion.cursor() as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchone()
    with get_connection() as propia:
        with propia.cursor() as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchone()


def ejecutar(sql: str, parametros: tuple = (), conexion=None) -> tuple[int, int]:
    """Ejecuta INSERT/UPDATE/DELETE y devuelve (filas_afectadas, ultimo_id).

    Con `conexion` participa en esa transaccion (no hace commit); sin ella
    abre una conexion propia y confirma.
    """
    if conexion is not None:
        with conexion.cursor() as cursor:
            afectadas = cursor.execute(sql, parametros)
            return afectadas, cursor.lastrowid
    with get_connection() as propia:
        with propia.cursor() as cursor:
            afectadas = cursor.execute(sql, parametros)
            ultimo_id = cursor.lastrowid
        propia.commit()
    return afectadas, ultimo_id


def ping() -> bool:
    """Indica si la base de datos responde (SELECT 1)."""
    try:
        consultar_uno("SELECT 1 AS ok")
        return True
    except pymysql.Error:
        return False
