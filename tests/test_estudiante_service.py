"""Pruebas de la importacion masiva de estudiantes (HUD03/HUD04) y del listado por docente."""

import pytest
from fastapi import HTTPException

from apis import estudiante as api
from schemas.estudiante import EstudianteUpdate, FilaImportada, ImportarIn
from services import estudiante_service as servicio
from tests.conftest import ConexionFalsa

DOCENTE = 4


def _fila(dni="11111111", nombres="Ana", apellidos="Perez", grado="3", fila=None) -> FilaImportada:
    return FilaImportada(dni=dni, nombres=nombres, apellidos=apellidos, grado=grado, fila=fila)


class _Bd:
    """Base falsa: estudiantes por DNI + registro de las escrituras."""

    def __init__(self, existentes=None, grados=(1, 2, 3, 4, 5, 6)):
        self.estudiantes: dict[str, dict] = {e["dni"]: e for e in (existentes or [])}
        self.grados = set(grados)
        self.creados: list[dict] = []
        self.actualizados: list[tuple] = []
        self.conexiones: list = []
        self.falla_al_crear = False


def _preparar(monkeypatch, bd: _Bd) -> ConexionFalsa:
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    monkeypatch.setattr(servicio.grado_repository, "existe_activo", lambda g: g in bd.grados)

    def obtener_por_dni(dni, conexion=None, bloquear=False):
        bd.conexiones.append(conexion)
        return bd.estudiantes.get(dni)

    def crear(datos, conexion=None):
        if bd.falla_al_crear:
            raise RuntimeError("fallo de la base")
        fila = {**datos, "id_estudiante": 100 + len(bd.creados), "estado": "AC"}
        bd.creados.append(datos)
        bd.estudiantes[datos["dni"]] = fila
        return fila

    def actualizar(id_estudiante, nombres, apellidos, id_grado, conexion=None):
        bd.actualizados.append((id_estudiante, nombres, apellidos, id_grado))

    monkeypatch.setattr(servicio.estudiante_repository, "obtener_por_dni", obtener_por_dni)
    monkeypatch.setattr(servicio.estudiante_repository, "crear", crear)
    monkeypatch.setattr(servicio.estudiante_repository, "actualizar_datos_importados", actualizar)
    return conexion


def _existente(dni="11111111", id_docente=DOCENTE, id_estudiante=7) -> dict:
    return {"id_estudiante": id_estudiante, "dni": dni, "id_docente": id_docente, "estado": "AC"}


# --- Altas ------------------------------------------------------------------


def test_dni_nuevo_se_crea_con_clave_vacia_y_el_docente(monkeypatch):
    bd = _Bd()
    conexion = _preparar(monkeypatch, bd)

    resultado = servicio.importar([_fila()], DOCENTE)

    assert resultado == {"creados": 1, "actualizados": 0, "rechazados": []}
    assert bd.creados == [
        {
            "dni": "11111111",
            "nombres": "Ana",
            "apellidos": "Perez",
            "id_grado": 3,
            "clave": "",
            "id_docente": DOCENTE,
        }
    ]
    assert conexion.commiteada and not conexion.revocada and conexion.cerrada


def test_todo_el_lote_va_en_la_misma_transaccion(monkeypatch):
    bd = _Bd()
    conexion = _preparar(monkeypatch, bd)
    servicio.importar([_fila("11111111"), _fila("22222222")], DOCENTE)
    assert bd.conexiones == [conexion, conexion]


# --- Actualizacion y propiedad del DNI --------------------------------------


def test_dni_del_mismo_docente_actualiza_nombres_apellidos_y_grado(monkeypatch):
    bd = _Bd([_existente()])
    _preparar(monkeypatch, bd)

    resultado = servicio.importar([_fila(nombres="Ana Maria", apellidos="Lopez", grado="5°")], DOCENTE)

    assert resultado == {"creados": 0, "actualizados": 1, "rechazados": []}
    assert bd.actualizados == [(7, "Ana Maria", "Lopez", 5)]
    assert bd.creados == []


def test_dni_de_otro_docente_se_rechaza_con_motivo(monkeypatch):
    bd = _Bd([_existente(id_docente=99)])
    _preparar(monkeypatch, bd)

    resultado = servicio.importar([_fila(fila=12)], DOCENTE)

    assert resultado["creados"] == resultado["actualizados"] == 0
    assert resultado["rechazados"] == [
        {"fila": 12, "dni": "11111111", "motivo": "El DNI ya pertenece a otro docente"}
    ]
    assert bd.actualizados == [] and bd.creados == []


def test_dni_sin_docente_no_se_toma_y_se_rechaza(monkeypatch):
    bd = _Bd([_existente(id_docente=None)])
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila()], DOCENTE)
    assert "sin docente asignado" in resultado["rechazados"][0]["motivo"]
    assert bd.actualizados == []


# --- Validacion por fila ----------------------------------------------------


@pytest.mark.parametrize(
    "grado, esperado",
    [("3", 3), ("3°", 3), ("3 °", 3), ("3º", 3), (" 3° ", 3), (3, 3), ("06", 6)],
)
def test_grado_con_o_sin_grado_se_convierte_a_numero(monkeypatch, grado, esperado):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    servicio.importar([_fila(grado=grado)], DOCENTE)
    assert bd.creados[0]["id_grado"] == esperado


@pytest.mark.parametrize("grado", ["tercero", "3.5", "", "°3", "3°A"])
def test_grado_que_no_es_numero_se_rechaza(monkeypatch, grado):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila(grado=grado)], DOCENTE)
    assert resultado["creados"] == 0
    assert "El grado debe ser un numero" in resultado["rechazados"][0]["motivo"]


def test_grado_inexistente_en_la_tabla_grado_se_rechaza(monkeypatch):
    bd = _Bd(grados=(1, 2, 3))
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila(grado="9°")], DOCENTE)
    assert resultado["rechazados"][0]["motivo"] == "El grado 9 no existe"
    assert bd.creados == []


@pytest.mark.parametrize("dni", ["1234567", "123456789", "1234567a", ""])
def test_dni_invalido_se_rechaza(monkeypatch, dni):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila(dni=dni)], DOCENTE)
    assert "exactamente 8 digitos" in resultado["rechazados"][0]["motivo"]
    assert bd.creados == []


@pytest.mark.parametrize("campo", ["nombres", "apellidos"])
def test_nombres_y_apellidos_son_obligatorios(monkeypatch, campo):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila(**{campo: "   "})], DOCENTE)
    assert "obligatorios" in resultado["rechazados"][0]["motivo"]


def test_dni_repetido_en_la_lista_solo_se_toma_la_primera_vez(monkeypatch):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    resultado = servicio.importar(
        [_fila(nombres="Primera", fila=2), _fila(nombres="Segunda", fila=3)], DOCENTE
    )
    assert resultado["creados"] == 1
    assert bd.creados[0]["nombres"] == "Primera"
    assert resultado["rechazados"] == [
        {"fila": 3, "dni": "11111111", "motivo": "El DNI esta repetido en la lista"}
    ]


def test_una_fila_mala_no_afecta_a_las_demas_y_se_informa_su_numero(monkeypatch):
    bd = _Bd([_existente("33333333", id_docente=99, id_estudiante=8)])
    _preparar(monkeypatch, bd)

    resultado = servicio.importar(
        [
            _fila("11111111", fila=2),
            _fila("2222", fila=3),  # dni invalido
            _fila("33333333", fila=4),  # de otro docente
            _fila("44444444", grado="9", fila=5),  # grado inexistente
            _fila("55555555", fila=6),
        ],
        DOCENTE,
    )

    assert (resultado["creados"], resultado["actualizados"]) == (2, 0)
    assert [r["fila"] for r in resultado["rechazados"]] == [3, 4, 5]
    assert {c["dni"] for c in bd.creados} == {"11111111", "55555555"}


def test_sin_numero_de_fila_se_usa_la_posicion_en_la_lista(monkeypatch):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    resultado = servicio.importar([_fila("11111111"), _fila("bad")], DOCENTE)
    assert resultado["rechazados"][0]["fila"] == 2


# --- Transaccion ------------------------------------------------------------


def test_si_la_base_falla_se_revierte_todo_el_lote(monkeypatch):
    bd = _Bd()
    conexion = _preparar(monkeypatch, bd)
    bd.falla_al_crear = True
    with pytest.raises(RuntimeError):
        servicio.importar([_fila()], DOCENTE)
    assert conexion.revocada and not conexion.commiteada and conexion.cerrada


def test_sincronizar_dos_veces_la_misma_lista_no_duplica(monkeypatch):
    bd = _Bd()
    _preparar(monkeypatch, bd)
    lista = [_fila("11111111"), _fila("22222222")]

    primera = servicio.importar(lista, DOCENTE)
    segunda = servicio.importar(lista, DOCENTE)

    assert (primera["creados"], primera["actualizados"]) == (2, 0)
    assert (segunda["creados"], segunda["actualizados"]) == (0, 2)
    assert len(bd.creados) == 2 and len(bd.estudiantes) == 2


# --- Esquema y listado por docente ------------------------------------------


def test_el_lote_no_puede_estar_vacio_ni_pasar_de_500_filas():
    with pytest.raises(ValueError):
        ImportarIn(filas=[])
    with pytest.raises(ValueError):
        ImportarIn(filas=[_fila() for _ in range(501)])
    assert len(ImportarIn(filas=[_fila() for _ in range(500)]).filas) == 500


def test_listar_pasa_el_docente_al_repository(monkeypatch):
    llamadas: list[tuple] = []
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "listar",
        lambda id_docente, estado=None: llamadas.append((id_docente, estado)) or [],
    )
    servicio.listar(DOCENTE, "AC")
    servicio.listar(DOCENTE)
    assert llamadas == [(DOCENTE, "AC"), (DOCENTE, None)]


def test_listar_rechaza_un_estado_invalido():
    with pytest.raises(ValueError, match="AC o IN"):
        servicio.listar(DOCENTE, "XX")


# --- Cada docente solo ve y edita a SUS estudiantes (404, no 403) -----------

OTRO_DOCENTE = 99


class _Repo:
    """Repository falso con registro de escrituras."""

    def __init__(self, estudiantes):
        self.estudiantes = {e["id_estudiante"]: e for e in estudiantes}
        self.escrituras: list[tuple] = []


def _repo(monkeypatch, estudiantes) -> _Repo:
    repo = _Repo(estudiantes)
    monkeypatch.setattr(
        servicio.estudiante_repository, "obtener_por_id", lambda i, conexion=None: repo.estudiantes.get(i)
    )

    def actualizar(id_estudiante, cambios):
        repo.escrituras.append((id_estudiante, dict(cambios)))
        return {**repo.estudiantes[id_estudiante], **cambios}

    monkeypatch.setattr(servicio.estudiante_repository, "actualizar", actualizar)
    monkeypatch.setattr(servicio.grado_repository, "existe_activo", lambda g: True)
    return repo


def _alumno(id_estudiante=7, id_docente=DOCENTE) -> dict:
    return {
        "id_estudiante": id_estudiante,
        "dni": "11111111",
        "nombres": "Ana",
        "apellidos": "Perez",
        "estado": "AC",
        "id_docente": id_docente,
        "id_grado": 3,
    }


def test_el_docente_a_cargo_obtiene_a_su_estudiante(monkeypatch):
    _repo(monkeypatch, [_alumno()])
    assert servicio.obtener(7, DOCENTE)["dni"] == "11111111"


@pytest.mark.parametrize("duenio", [OTRO_DOCENTE, None])
def test_otro_docente_o_estudiante_sin_docente_no_se_obtiene(monkeypatch, duenio):
    _repo(monkeypatch, [_alumno(id_docente=duenio)])
    assert servicio.obtener(7, DOCENTE) is None


def test_estudiante_inexistente_no_se_obtiene(monkeypatch):
    _repo(monkeypatch, [])
    assert servicio.obtener(7, DOCENTE) is None


def test_un_docente_sin_id_nunca_obtiene_nada(monkeypatch):
    _repo(monkeypatch, [_alumno(id_docente=None)])
    assert servicio.obtener(7, None) is None  # None == None no debe abrir la puerta


def test_el_docente_a_cargo_puede_actualizar(monkeypatch):
    repo = _repo(monkeypatch, [_alumno()])
    resultado = servicio.actualizar(7, EstudianteUpdate(nombres="Ana Maria"), DOCENTE)
    assert resultado["nombres"] == "Ana Maria"
    assert repo.escrituras == [(7, {"nombres": "Ana Maria"})]


def test_otro_docente_no_puede_actualizar_y_no_se_escribe_nada(monkeypatch):
    repo = _repo(monkeypatch, [_alumno(id_docente=OTRO_DOCENTE)])
    assert servicio.actualizar(7, EstudianteUpdate(nombres="Hackeado"), DOCENTE) is None
    assert repo.escrituras == []


def test_el_docente_a_cargo_puede_dar_de_baja(monkeypatch):
    repo = _repo(monkeypatch, [_alumno()])
    assert servicio.eliminar(7, DOCENTE) is True
    assert repo.escrituras == [(7, {"estado": "IN"})]


@pytest.mark.parametrize("duenio", [OTRO_DOCENTE, None])
def test_otro_docente_no_puede_dar_de_baja_y_no_se_escribe_nada(monkeypatch, duenio):
    repo = _repo(monkeypatch, [_alumno(id_docente=duenio)])
    assert servicio.eliminar(7, DOCENTE) is False
    assert repo.escrituras == []


# --- Endpoints: el 404 de un estudiante ajeno es idéntico al de uno que no existe


def _llamar(funcion, *args, **kwargs):
    """Devuelve el HTTPException que lanza el endpoint (o None si responde bien)."""
    try:
        funcion(*args, **kwargs)
    except HTTPException as error:
        return error
    return None


def _endpoints(id_estudiante, docente):
    cuerpo = EstudianteUpdate(nombres="X")
    return {
        "GET": lambda: api.obtener(id_estudiante, docente=docente),
        "PUT": lambda: api.actualizar(id_estudiante, cuerpo, docente=docente),
        "DELETE": lambda: api.eliminar(id_estudiante, docente=docente),
    }


@pytest.mark.parametrize("metodo", ["GET", "PUT", "DELETE"])
def test_endpoint_de_estudiante_ajeno_responde_404_igual_que_inexistente(monkeypatch, metodo):
    _repo(monkeypatch, [_alumno(7, id_docente=OTRO_DOCENTE)])
    docente = {"id_docente": DOCENTE}

    ajeno = _llamar(_endpoints(7, docente)[metodo])
    inexistente = _llamar(_endpoints(12345, docente)[metodo])

    assert ajeno is not None and ajeno.status_code == 404  # 404, nunca 403
    assert (ajeno.status_code, ajeno.detail) == (inexistente.status_code, inexistente.detail)


def test_endpoint_responde_normal_para_el_docente_a_cargo(monkeypatch):
    repo = _repo(monkeypatch, [_alumno()])
    docente = {"id_docente": DOCENTE}

    assert api.obtener(7, docente=docente)["id_estudiante"] == 7
    assert api.actualizar(7, EstudianteUpdate(nombres="Luz"), docente=docente)["nombres"] == "Luz"
    assert api.eliminar(7, docente=docente) is None  # 204
    assert [e[1] for e in repo.escrituras] == [{"nombres": "Luz"}, {"estado": "IN"}]


def test_el_borrado_logico_de_un_ajeno_no_lo_desactiva(monkeypatch):
    repo = _repo(monkeypatch, [_alumno(id_docente=OTRO_DOCENTE)])
    _llamar(api.eliminar, 7, docente={"id_docente": DOCENTE})
    assert repo.estudiantes[7]["estado"] == "AC" and repo.escrituras == []
