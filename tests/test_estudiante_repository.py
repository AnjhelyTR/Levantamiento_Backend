"""Comportamiento real de `estudiante_repository` (listado por docente, clave vacia).

Igual que test_estudiante_libro_repository.py: el SQL REAL del repository se
ejecuta contra SQLite en memoria (solo se adaptan `%s` -> `?`).
"""

import sqlite3

import pytest

from repositories import estudiante_repository as repo

_ESQUEMA = """
CREATE TABLE grado (id_grado INTEGER PRIMARY KEY, nombres TEXT NOT NULL);
CREATE TABLE estudiante (
    id_estudiante INTEGER PRIMARY KEY AUTOINCREMENT,
    dni TEXT NOT NULL UNIQUE,
    nombres TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    fecha_nacimiento TEXT,
    clave TEXT NOT NULL,
    cantidad_copas INTEGER NOT NULL DEFAULT 0,
    estado TEXT NOT NULL DEFAULT 'AC',
    id_docente INTEGER,
    id_grado INTEGER NOT NULL
);
"""


@pytest.fixture
def bd(monkeypatch):
    conexion = sqlite3.connect(":memory:")
    conexion.row_factory = sqlite3.Row
    conexion.executescript(_ESQUEMA)
    conexion.executemany("INSERT INTO grado VALUES (?, ?)", [(1, "1.º grado"), (3, "3.º grado")])
    conexion.executemany(
        """INSERT INTO estudiante (dni, nombres, apellidos, clave, estado, id_docente, id_grado)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [
            ("11111111", "Zoe", "Alvarez", "hash", "AC", 4, 3),
            ("22222222", "Ana", "Zapata", "hash", "AC", 4, 1),
            ("33333333", "Beto", "Rojas", "", "AC", 5, 1),  # de otro docente, importado
            ("44444444", "Cleo", "Mora", "hash", "IN", 4, 1),  # inactivo
            ("55555555", "Dan", "Solo", "hash", "AC", None, 1),  # sin docente
        ],
    )
    conexion.commit()

    def ejecutar(sql, parametros=(), conexion_externa=None):
        cursor = conexion.execute(sql.replace("%s", "?"), parametros)
        conexion.commit()
        return cursor.rowcount, cursor.lastrowid

    def consultar_uno(sql, parametros=(), conexion_externa=None):
        # SQLite no tiene FOR UPDATE: se quita, el resto del SQL es el real.
        fila = conexion.execute(
            sql.replace("%s", "?").replace("FOR UPDATE", ""), parametros
        ).fetchone()
        return dict(fila) if fila else None

    def consultar(sql, parametros=(), conexion_externa=None):
        return [dict(f) for f in conexion.execute(sql.replace("%s", "?"), parametros)]

    monkeypatch.setattr(repo.database, "ejecutar", ejecutar)
    monkeypatch.setattr(repo.database, "consultar_uno", consultar_uno)
    monkeypatch.setattr(repo.database, "consultar", consultar)
    yield conexion
    conexion.close()


def _dnis(filas):
    return [f["dni"] for f in filas]


def test_listar_de_un_docente_solo_devuelve_sus_estudiantes_ordenados(bd):
    # Alvarez antes que Zapata; no aparecen los de otro docente ni los sin docente.
    assert _dnis(repo.listar(id_docente=4)) == ["11111111", "44444444", "22222222"]


def test_listar_de_un_docente_respeta_el_filtro_de_estado(bd):
    assert _dnis(repo.listar(4, "AC")) == ["11111111", "22222222"]
    assert _dnis(repo.listar(4, "IN")) == ["44444444"]


def test_listar_de_otro_docente_no_ve_los_del_primero(bd):
    assert _dnis(repo.listar(id_docente=5)) == ["33333333"]
    assert repo.listar(id_docente=99) == []


def test_listar_siempre_exige_docente_y_nunca_trae_estudiantes_sin_docente(bd):
    # El listado ya no existe "sin docente": cada docente solo ve a los suyos y
    # el estudiante sin docente (55555555) no aparece en la lista de nadie.
    with pytest.raises(TypeError):
        repo.listar()
    for id_docente in (4, 5, 99):
        assert "55555555" not in _dnis(repo.listar(id_docente))
    assert len(repo.listar(4)) + len(repo.listar(5)) == 4


def test_obtener_por_dni_no_expone_la_clave(bd):
    fila = repo.obtener_por_dni("33333333")
    assert fila["id_docente"] == 5 and fila["id_grado"] == 1
    assert "clave" not in fila
    assert repo.obtener_por_dni("00000000") is None


def test_actualizar_datos_importados_solo_toca_nombres_apellidos_y_grado(bd):
    repo.actualizar_datos_importados(1, "Zoe Maria", "Alvarez Diaz", 1)
    fila = bd.execute("SELECT * FROM estudiante WHERE id_estudiante = 1").fetchone()
    assert (fila["nombres"], fila["apellidos"], fila["id_grado"]) == ("Zoe Maria", "Alvarez Diaz", 1)
    assert (fila["clave"], fila["id_docente"], fila["cantidad_copas"]) == ("hash", 4, 0)


def test_completar_registro_solo_funciona_con_clave_vacia(bd):
    assert repo.completar_registro(3, "hash-nuevo", "2016-05-04") is True
    fila = bd.execute("SELECT clave, fecha_nacimiento FROM estudiante WHERE id_estudiante = 3").fetchone()
    assert (fila["clave"], fila["fecha_nacimiento"]) == ("hash-nuevo", "2016-05-04")

    # Una cuenta que ya tiene clave no se pisa.
    assert repo.completar_registro(1, "otro-hash", None) is False
    assert bd.execute("SELECT clave FROM estudiante WHERE id_estudiante = 1").fetchone()[0] == "hash"


def test_completar_registro_sin_fecha_conserva_la_que_habia(bd):
    bd.execute("UPDATE estudiante SET fecha_nacimiento = '2015-01-02' WHERE id_estudiante = 3")
    repo.completar_registro(3, "h", None)
    fila = bd.execute("SELECT fecha_nacimiento FROM estudiante WHERE id_estudiante = 3").fetchone()
    assert fila[0] == "2015-01-02"
