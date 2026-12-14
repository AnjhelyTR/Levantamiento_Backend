"""Excepciones de negocio compartidas por todos los services.

Ambas heredan de ValueError para que las pruebas unitarias puedan esperar
ValueError; main.py les asigna ademas un codigo HTTP propio (ademas del
handler general ValueError -> 400 que ya existia):

    ConflictoDeNegocio -> 409 (el recurso choca con una regla: limite,
                         duplicado, canje insuficiente, ...)
    NoAutenticado      -> 401 (DNI/contrasena invalidos o cuenta IN)
"""


class ConflictoDeNegocio(ValueError):
    """Regla de negocio en conflicto con el estado actual del recurso (409)."""


class NoAutenticado(ValueError):
    """Credenciales invalidas o cuenta que no puede iniciar sesion (401)."""
