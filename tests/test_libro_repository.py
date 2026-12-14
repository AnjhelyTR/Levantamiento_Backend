"""Catalogo de libros ocultando los ya descargados (HUE17, criterio 1).

Igual que `test_estudiante_libro_repository.py`, se ejecuta el SQL REAL del
repository contra SQLite en memoria y se comprueban efectos (que libros salen),
no el texto del SQL. Solo se adaptan los detalles de dialecto MySQL: `%s` ->
`?` y la subconsulta del autor (`GROUP_CONCAT ... SEPARATOR`), que SQLite no
entiende y que aqui no se prueba.
"""

import re
import sqlite3

import pytest

from repositories import libro_repository as repo

_ESQUEMA = """
CREATE TABLE categoria (id_categoria INTEGER PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE libro (
    id_libro INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    descripcion TEXT,
    edad_recomendada INTEGER NOT NULL DEFAULT 0,
    estado TEXT NOT NULL DEFAULT 'AC',
    id_categoria INTEGER NOT NULL,
    fecha_publicacion TEXT,
    total_paginas INTEGER NOT NULL DEFAULT 5,
    archivo_url TEXT
);
CREATE TABLE estudiante_libro (
    id_estudiante INTEGER NOT NULL,
    id_libro INTEGER NOT NULL,
    estado_descarga TEXT NOT NULL DEFAULT 'NO',
    terminado TEXT NOT NULL DEFAULT 'NO',
    paginas_leidas INTEGER NOT NULL DEFAULT 0,
    pagina_actual INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (id_estudiante, id_libro)
);
"""


def _adaptar(sql: str) -> str:
    sql = re.sub(r"\(SELECT GROUP_CONCAT.*?\) AS autor", "NULL AS autor", sql, flags=re.S)
    return sql.replace("%s", "?")


@pytest.fixture
def bd(monkeypatch):
    """Libros 1..4: el 1 descargado, el 2 eliminado (fila en 'NO'), 3 y 4 sin fila."""
    conexion = sqlite3.connect(":memory:")
    conexion.row_factory = sqlite3.Row
    conexion.executescript(_ESQUEMA)
    conexion.execute("INSERT INTO categoria VALUES (1, 'Cuentos')")
    conexion.executemany(
        "INSERT INTO libro (id_libro, titulo, id_categoria) VALUES (?, ?, 1)",
        [(1, "Libro 1"), (2, "Libro 2"), (3, "Libro 3"), (4, "Libro 4")],
    )
    conexion.executemany(
        """INSERT INTO estudiante_libro
           (id_estudiante, id_libro, estado_descarga, paginas_leidas)
           VALUES (7, ?, ?, ?)""",
        [(1, "SI", 3), (2, "NO", 4)],
    )
    # Descarga de OTRO estudiante: no debe afectar al catalogo del 7.
    conexion.execute(
        "INSERT INTO estudiante_libro (id_estudiante, id_libro, estado_descarga) "
        "VALUES (8, 3, 'SI')"
    )
    conexion.commit()

    def consultar(sql, parametros=(), conexion_externa=None):
        return [dict(f) for f in conexion.execute(_adaptar(sql), parametros).fetchall()]

    monkeypatch.setattr(repo.database, "consultar", consultar)
    yield conexion
    conexion.close()


def _ids(filas):
    return [f["id_libro"] for f in filas]


def test_sin_el_filtro_el_catalogo_incluye_los_descargados(bd):
    assert _ids(repo.listar(7)) == [1, 2, 3, 4]


def test_con_el_filtro_se_ocultan_solo_los_descargados(bd):
    assert _ids(repo.listar(7, solo_no_descargados=True)) == [2, 3, 4]


def test_un_libro_eliminado_vuelve_a_aparecer_con_su_avance(bd):
    libro_2 = next(
        f for f in repo.listar(7, solo_no_descargados=True) if f["id_libro"] == 2
    )
    assert libro_2["estado_descarga"] == "NO"
    assert libro_2["paginas_leidas"] == 4  # el avance se conserva (R4)


def test_las_descargas_de_otro_estudiante_no_cuentan(bd):
    assert 3 in _ids(repo.listar(7, solo_no_descargados=True))
    assert 3 not in _ids(repo.listar(8, solo_no_descargados=True))


def test_el_filtro_se_combina_con_los_demas(bd):
    assert _ids(repo.listar(7, id_categoria=99, solo_no_descargados=True)) == []
