"""Comportamiento real de `eliminar_descarga` (HUE18) sobre una BD de prueba.

El proyecto no tiene una MySQL de pruebas, asi que se ejecuta el SQL REAL del
repository contra SQLite en memoria. Solo se adaptan dos detalles del dialecto
(`%s` -> `?` y `NOW()` -> `CURRENT_TIMESTAMP`); las consultas probadas no usan
nada mas especifico de MySQL. Se comprueban efectos, no el texto del SQL:
la fila sigue existiendo, `estado_descarga` pasa a 'NO', el avance no cambia y
las copas del estudiante tampoco.
"""

import sqlite3

import pytest

from repositories import estudiante_libro_repository as repo

_ESQUEMA = """
CREATE TABLE estudiante (
    id_estudiante INTEGER PRIMARY KEY,
    cantidad_copas INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE libro (
    id_libro INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    total_paginas INTEGER NOT NULL,
    archivo_url TEXT
);
CREATE TABLE estudiante_libro (
    id_estudiante INTEGER NOT NULL,
    id_libro INTEGER NOT NULL,
    estado_descarga TEXT NOT NULL DEFAULT 'NO',
    fecha_descarga TEXT,
    fecha_eliminacion TEXT,
    paginas_leidas INTEGER NOT NULL DEFAULT 0,
    terminado TEXT NOT NULL DEFAULT 'NO',
    fecha_terminado TEXT,
    pagina_actual INTEGER NOT NULL DEFAULT 1,
    tiempo_lectura INTEGER NOT NULL DEFAULT 0,
    fecha_ultima_lectura TEXT,
    estado TEXT NOT NULL DEFAULT 'AC',
    PRIMARY KEY (id_estudiante, id_libro)
);
"""


def _adaptar(sql: str) -> str:
    return sql.replace("%s", "?").replace("NOW()", "CURRENT_TIMESTAMP")


@pytest.fixture
def bd(monkeypatch):
    """SQLite en memoria con un estudiante, 3 libros y 2 descargas activas."""
    conexion = sqlite3.connect(":memory:")
    conexion.row_factory = sqlite3.Row
    conexion.executescript(_ESQUEMA)
    conexion.execute("INSERT INTO estudiante VALUES (1, 12)")
    conexion.executemany(
        "INSERT INTO libro VALUES (?, ?, ?, ?)",
        [(3, "Libro 3", 5, "libro/3.json"), (4, "Libro 4", 8, "libro/4.json"),
         (5, "Libro 5", 6, "libro/5.json")],
    )
    conexion.executemany(
        """INSERT INTO estudiante_libro
           (id_estudiante, id_libro, estado_descarga, fecha_descarga,
            paginas_leidas, pagina_actual, tiempo_lectura, terminado)
           VALUES (1, ?, 'SI', '2026-01-01 10:00:00', ?, ?, ?, ?)""",
        [(3, 4, 5, 700, "SI"), (4, 2, 3, 300, "NO")],
    )
    conexion.commit()

    def ejecutar(sql, parametros=(), conexion_externa=None):
        cursor = conexion.execute(_adaptar(sql), parametros)
        conexion.commit()
        return cursor.rowcount, cursor.lastrowid

    def consultar_uno(sql, parametros=(), conexion_externa=None):
        fila = conexion.execute(_adaptar(sql), parametros).fetchone()
        return dict(fila) if fila else None

    monkeypatch.setattr(repo.database, "ejecutar", ejecutar)
    monkeypatch.setattr(repo.database, "consultar_uno", consultar_uno)
    yield conexion
    conexion.close()


def _fila(bd, id_libro):
    fila = bd.execute(
        "SELECT * FROM estudiante_libro WHERE id_estudiante = 1 AND id_libro = ?",
        (id_libro,),
    ).fetchone()
    return dict(fila) if fila else None


def _copas(bd):
    return bd.execute("SELECT cantidad_copas FROM estudiante WHERE id_estudiante = 1").fetchone()[0]


def test_eliminar_marca_no_descargado_y_registra_la_fecha(bd):
    assert repo.eliminar_descarga(1, 3) is True

    fila = _fila(bd, 3)
    assert fila is not None  # la fila NUNCA se borra (R4)
    assert fila["estado_descarga"] == "NO"
    assert fila["fecha_eliminacion"] is not None


def test_eliminar_conserva_el_avance_del_libro(bd):
    antes = _fila(bd, 3)
    repo.eliminar_descarga(1, 3)
    despues = _fila(bd, 3)

    for campo in ("paginas_leidas", "pagina_actual", "tiempo_lectura", "terminado", "fecha_terminado"):
        assert despues[campo] == antes[campo], campo
    assert despues["paginas_leidas"] == 4


def test_eliminar_no_resta_copas_ni_toca_otros_libros(bd):
    otro_antes = _fila(bd, 4)
    repo.eliminar_descarga(1, 3)

    assert _copas(bd) == 12
    assert _fila(bd, 4) == otro_antes


def test_eliminar_libera_un_cupo(bd):
    assert repo.contar_descargas_activas(1) == 2
    repo.eliminar_descarga(1, 3)
    assert repo.contar_descargas_activas(1) == 1


def test_eliminar_dos_veces_o_libro_sin_descarga_devuelve_false(bd):
    assert repo.eliminar_descarga(1, 3) is True
    assert repo.eliminar_descarga(1, 3) is False  # ya estaba en 'NO'
    assert repo.eliminar_descarga(1, 5) is False  # sin fila para ese libro
    assert _fila(bd, 5) is None
    assert _fila(bd, 3) is not None


def test_las_estadisticas_siguen_contando_un_libro_eliminado(bd):
    repo.eliminar_descarga(1, 3)
    totales = repo.totales(1)
    assert totales["paginas_leidas"] == 6  # 4 + 2, sin perder las del libro eliminado
    assert totales["libros_terminados"] == 1
