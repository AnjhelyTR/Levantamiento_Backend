"""Reglas de negocio del sistema (estado del servicio)."""

from repositories import database


def estado() -> dict:
    """Devuelve el estado del API y de la conexion con la base de datos."""
    conectado = database.ping()
    return {
        "status": "ok" if conectado else "degradado",
        "database": "up" if conectado else "down",
        "captura": "SQL puro (repositories/)",
    }