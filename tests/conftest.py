"""Configuración común de las pruebas.

Las pruebas son UNITARIAS: no necesitan MySQL porque los repositories se
sustituyen con monkeypatch y las transacciones usan la conexion falsa de aqui.
"""

import sys
from pathlib import Path

# Permite importar 'main', 'services', 'repositories'... desde backend/.
RAIZ_BACKEND = Path(__file__).resolve().parents[1]
if str(RAIZ_BACKEND) not in sys.path:
    sys.path.insert(0, str(RAIZ_BACKEND))


class CursorFalso:
    """Cursor minimalista para las conexiones falsas (no toca la BD)."""

    def __init__(self):
        self.lastrowid = 1
        self.ejecuciones: list = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, parametros=None):
        self.ejecuciones.append((sql, parametros))
        return 1

    def executemany(self, sql, filas):
        self.ejecuciones.append((sql, filas))
        return len(filas)

    def fetchone(self):
        return None

    def fetchall(self):
        return []


class ConexionFalsa:
    """Conexion stub con commit/rollback/close registrables."""

    def __init__(self):
        self.commiteada = False
        self.revocada = False
        self.cerrada = False
        self.cursor_falso = CursorFalso()

    def cursor(self):
        return self.cursor_falso

    def commit(self):
        self.commiteada = True

    def rollback(self):
        self.revocada = True

    def close(self):
        self.cerrada = True
