"""Hash de contrasenas sin librerias externas (PBKDF2-HMAC-SHA256).

Formato guardado: pbkdf2_sha256$<iteraciones>$<sal>$<digesto_hex>
"""

import hashlib
import hmac
import secrets

_ALGORITMO = "sha256"
_ITERACIONES = 200_000
_SAL_ENTROPIA = 16


def hashear(contrasena: str) -> str:
    """Convierte una contrasena en texto plano a su hash con sal aleatoria."""
    sal = secrets.token_hex(_SAL_ENTROPIA)
    digesto = hashlib.pbkdf2_hmac(
        _ALGORITMO,
        contrasena.encode("utf-8"),
        sal.encode("utf-8"),
        _ITERACIONES,
    )
    return f"pbkdf2_{_ALGORITMO}${_ITERACIONES}${sal}${digesto.hex()}"


def verificar(contrasena: str, guardado: str | None) -> bool:
    """Compara una contrasena en texto plano contra el hash almacenado."""
    if not guardado:
        return False
    try:
        _, iteraciones, sal, digesto = guardado.split("$")
        calculado = hashlib.pbkdf2_hmac(
            _ALGORITMO,
            contrasena.encode("utf-8"),
            sal.encode("utf-8"),
            int(iteraciones),
        )
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(digesto, calculado.hex())