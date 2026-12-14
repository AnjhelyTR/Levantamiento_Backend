"""Pruebas de la gestion de docentes (crear, editar y eliminar)."""

import pytest

from schemas.docente import DocenteCreate, DocenteUpdate
from services import contrasena_service
from services import docente_service as servicio
from services.excepciones import ConflictoDeNegocio

CORREO = "ana@gmail.com"


def _registro(**cambios) -> DocenteCreate:
    datos = {
        "nombres": "Ana",
        "apellidos": "Paredes",
        "correo": CORREO,
        "contrasena": "secreto1",
        "id_institucion": 1,
    }
    datos.update(cambios)
    return DocenteCreate(**datos)


def _preparar(monkeypatch, existe_correo=False, estudiantes=0, existente=True):
    repo = servicio.docente_repository
    monkeypatch.setattr(repo, "existe_correo", lambda correo: existe_correo)
    monkeypatch.setattr(repo, "existe_institucion", lambda id_institucion: id_institucion == 1)
    monkeypatch.setattr(repo, "contar_estudiantes", lambda id_docente: estudiantes)
    monkeypatch.setattr(repo, "obtener_por_correo", lambda correo: None)
    monkeypatch.setattr(
        repo,
        "obtener_por_id",
        lambda id_docente: {"id_docente": id_docente, "correo": CORREO} if existente else None,
    )
    guardados: list[dict] = []
    monkeypatch.setattr(
        repo, "crear", lambda datos: guardados.append(datos) or {**datos, "id_docente": 7}
    )
    monkeypatch.setattr(
        repo,
        "actualizar",
        lambda id_docente, datos: guardados.append(datos) or {"id_docente": id_docente, **datos},
    )
    borrados: list[int] = []
    monkeypatch.setattr(repo, "eliminar", lambda id_docente: borrados.append(id_docente) or True)
    return guardados, borrados


def test_crear_guarda_la_contrasena_con_hash(monkeypatch):
    guardados, _ = _preparar(monkeypatch)

    servicio.crear(_registro())

    assert guardados[0]["contrasena"] != "secreto1"
    assert contrasena_service.verificar("secreto1", guardados[0]["contrasena"])


def test_crear_rechaza_correo_que_no_es_gmail(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="Gmail"):
        servicio.crear(_registro(correo="ana@colegio.edu.pe"))


def test_crear_rechaza_contrasena_corta(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="al menos"):
        servicio.crear(_registro(contrasena="123"))


def test_crear_rechaza_correo_duplicado(monkeypatch):
    _preparar(monkeypatch, existe_correo=True)
    with pytest.raises(ConflictoDeNegocio):
        servicio.crear(_registro())


def test_crear_rechaza_institucion_inexistente(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="no existe"):
        servicio.crear(_registro(id_institucion=99))


def test_actualizar_sin_contrasena_la_conserva(monkeypatch):
    guardados, _ = _preparar(monkeypatch)

    servicio.actualizar(7, DocenteUpdate(nombres="Ana Maria"))

    assert guardados[0] == {"nombres": "Ana Maria"}


def test_actualizar_inexistente_devuelve_none(monkeypatch):
    _preparar(monkeypatch, existente=False)
    assert servicio.actualizar(7, DocenteUpdate(nombres="X")) is None


def test_actualizar_rechaza_correo_de_otro_docente(monkeypatch):
    _preparar(monkeypatch)
    monkeypatch.setattr(
        servicio.docente_repository,
        "obtener_por_correo",
        lambda correo: {"id_docente": 99, "correo": correo},
    )
    with pytest.raises(ConflictoDeNegocio):
        servicio.actualizar(7, DocenteUpdate(correo="otra@gmail.com"))


def test_actualizar_rechaza_estado_invalido(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="AC o IN"):
        servicio.actualizar(7, DocenteUpdate(estado="XX"))


def test_eliminar_con_estudiantes_asignados_da_conflicto(monkeypatch):
    _, borrados = _preparar(monkeypatch, estudiantes=3)
    with pytest.raises(ConflictoDeNegocio, match="Desvincúlalos primero"):
        servicio.eliminar(7)
    assert borrados == []


def test_eliminar_sin_estudiantes_borra_y_devuelve_true(monkeypatch):
    _, borrados = _preparar(monkeypatch)
    assert servicio.eliminar(7) is True
    assert borrados == [7]


def test_eliminar_inexistente_devuelve_false(monkeypatch):
    _preparar(monkeypatch, existente=False)
    assert servicio.eliminar(7) is False


# --- Cada docente solo gestiona su propia cuenta (API) ----------------------

YO = {"id_docente": 7, "rol": "docente"}
OTRO = 8


def _api(monkeypatch, estudiantes=0):
    from apis import docente as api

    _, borrados = _preparar(monkeypatch, estudiantes=estudiantes)
    return api, borrados


def _404(excepcion):
    from fastapi import HTTPException

    assert isinstance(excepcion.value, HTTPException)
    assert excepcion.value.status_code == 404
    return excepcion.value.detail


def test_ver_otro_docente_da_el_mismo_404_que_un_id_inexistente(monkeypatch):
    api, _ = _api(monkeypatch)
    with pytest.raises(Exception) as ajeno:
        api.obtener(OTRO, YO)
    monkeypatch.setattr(servicio.docente_repository, "obtener_por_id", lambda i: None)
    with pytest.raises(Exception) as inexistente:
        api.obtener(YO["id_docente"], YO)
    assert _404(ajeno) == _404(inexistente) == "Docente no encontrado"


def test_ver_la_propia_cuenta_funciona(monkeypatch):
    api, _ = _api(monkeypatch)
    assert api.obtener(7, YO)["id_docente"] == 7


def test_editar_otro_docente_da_404_y_no_guarda(monkeypatch):
    api, _ = _api(monkeypatch)
    guardados, _ = _preparar(monkeypatch)
    with pytest.raises(Exception) as e:
        api.actualizar(OTRO, DocenteUpdate(nombres="X"), YO)
    assert _404(e) == "Docente no encontrado"
    assert guardados == []


def test_cambiar_estado_de_otro_docente_da_404_y_no_guarda(monkeypatch):
    api, _ = _api(monkeypatch)
    guardados, _ = _preparar(monkeypatch)
    with pytest.raises(Exception) as e:
        api.actualizar(OTRO, DocenteUpdate(estado="AC"), YO)
    _404(e)
    assert guardados == []


def test_editar_la_propia_cuenta_guarda(monkeypatch):
    api, _ = _api(monkeypatch)
    assert api.actualizar(7, DocenteUpdate(nombres="Ana Maria"), YO)["nombres"] == "Ana Maria"


def test_eliminar_otro_docente_da_404_y_no_borra(monkeypatch):
    api, borrados = _api(monkeypatch)
    with pytest.raises(Exception) as e:
        api.eliminar(OTRO, YO)
    assert _404(e) == "Docente no encontrado"
    assert borrados == []


def test_eliminar_la_propia_cuenta_con_estudiantes_no_borra(monkeypatch):
    api, borrados = _api(monkeypatch, estudiantes=2)
    with pytest.raises(ConflictoDeNegocio, match="Desvincúlalos primero"):
        api.eliminar(7, YO)
    assert borrados == []


def test_eliminar_la_propia_cuenta_sin_estudiantes_borra(monkeypatch):
    api, borrados = _api(monkeypatch)
    api.eliminar(7, YO)
    assert borrados == [7]


def test_listar_solo_devuelve_la_cuenta_del_docente_logueado(monkeypatch):
    api, _ = _api(monkeypatch)
    monkeypatch.setattr(
        servicio.docente_repository,
        "listar",
        lambda estado=None: [{"id_docente": 7}, {"id_docente": 8}, {"id_docente": 9}],
    )
    assert api.listar(YO, None) == [{"id_docente": 7}]
