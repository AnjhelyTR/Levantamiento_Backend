"""Pruebas de descargas (maximo 10, HUE16-19) y lectura (1 copa por pagina nueva, HUE05)."""

import pytest

from schemas.estudiante_libro import LecturaCreate
from services import estudiante_libro_service as servicio
from services.excepciones import ConflictoDeNegocio
from tests.conftest import ConexionFalsa


def _fila(**cambios) -> dict:
    fila = {
        "id_estudiante": 1,
        "id_libro": 3,
        "titulo": "T",
        "total_paginas": 5,
        "archivo_url": "libro/t.json",
        "estado_descarga": "SI",
        "paginas_leidas": 0,
        "pagina_actual": 1,
        "tiempo_lectura": 0,
        "terminado": "NO",
    }
    fila.update(cambios)
    return fila


# --- Descargas --------------------------------------------------------------


def _preparar_descarga(monkeypatch, activas, fila=None, existe_libro=True):
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    monkeypatch.setattr(
        servicio.libro_repository,
        "obtener",
        lambda est, libro: {"id_libro": libro} if existe_libro else None,
    )
    monkeypatch.setattr(servicio.estudiante_repository, "bloquear", lambda est, con: None)
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "obtener",
        lambda est, libro, conexion=None, bloquear=False: fila,
    )
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "contar_descargas_activas",
        lambda est, conexion=None: activas,
    )
    activadas: list[tuple] = []
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "activar_descarga",
        lambda est, libro, conexion=None: activadas.append((est, libro)),
    )
    return activadas, conexion


def test_descarga_con_9_activas_permite(monkeypatch):
    activadas, conexion = _preparar_descarga(monkeypatch, activas=9)
    servicio.descargar(1, 3)
    assert activadas == [(1, 3)]
    assert conexion.commiteada and not conexion.revocada and conexion.cerrada


def test_descarga_con_10_activas_se_bloquea(monkeypatch):
    activadas, conexion = _preparar_descarga(monkeypatch, activas=10)
    with pytest.raises(ConflictoDeNegocio, match="Ya tienes 10 libros descargados"):
        servicio.descargar(1, 3)
    assert activadas == []
    assert conexion.revocada and not conexion.commiteada


def test_descarga_repetida_es_conflicto(monkeypatch):
    activadas, _ = _preparar_descarga(monkeypatch, activas=1, fila=_fila())
    with pytest.raises(ConflictoDeNegocio, match="Ya tienes este libro descargado"):
        servicio.descargar(1, 3)
    assert activadas == []


def test_volver_a_descargar_un_libro_eliminado_reactiva(monkeypatch):
    fila = _fila(estado_descarga="NO", paginas_leidas=4)
    activadas, _ = _preparar_descarga(monkeypatch, activas=2, fila=fila)
    assert servicio.descargar(1, 3)["paginas_leidas"] == 4  # el avance se conserva
    assert activadas == [(1, 3)]


def test_descargar_libro_inexistente_devuelve_none(monkeypatch):
    activadas, _ = _preparar_descarga(monkeypatch, activas=0, existe_libro=False)
    assert servicio.descargar(1, 99) is None
    assert activadas == []


def test_contador_de_descargas(monkeypatch):
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "listar",
        lambda est, solo_descargados=False: [_fila()] * 7,
    )
    datos = servicio.listar_descargas(1)
    assert (datos["descargas_activas"], datos["limite_descargas"]) == (7, 10)


# --- Eliminar (HUE18) -------------------------------------------------------


def _fallar_si_se_llama(nombre):
    def _falla(*args, **kwargs):
        raise AssertionError(f"eliminar no debe llamar a {nombre}")

    return _falla


@pytest.mark.parametrize("hubo_fila", [True, False])
def test_eliminar_delega_en_el_repository_y_devuelve_su_resultado(monkeypatch, hubo_fila):
    llamadas: list[tuple] = []
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "eliminar_descarga",
        lambda est, libro: llamadas.append((est, libro)) or hubo_fila,
    )
    assert servicio.eliminar(1, 3) is hubo_fila
    assert llamadas == [(1, 3)]


def test_eliminar_no_resta_copas_ni_borra_la_fila(monkeypatch):
    monkeypatch.setattr(
        servicio.estudiante_libro_repository, "eliminar_descarga", lambda est, libro: True
    )
    # Cualquier otra escritura (copas, lectura, borrado) haria fallar la prueba.
    monkeypatch.setattr(
        servicio.estudiante_repository, "sumar_copas", _fallar_si_se_llama("sumar_copas")
    )
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "registrar_lectura",
        _fallar_si_se_llama("registrar_lectura"),
    )
    monkeypatch.setattr(servicio.database, "ejecutar", _fallar_si_se_llama("database.ejecutar"))
    assert servicio.eliminar(1, 3) is True


def test_endpoint_eliminar_responde_sin_error_si_se_quito(monkeypatch):
    from apis import estudiante_libro as api

    monkeypatch.setattr(api.estudiante_libro_service, "eliminar", lambda est, libro: True)
    assert api.eliminar(3, {"id_estudiante": 1}) is None  # 204 sin cuerpo


def test_endpoint_eliminar_devuelve_404_si_no_estaba_descargado(monkeypatch):
    from fastapi import HTTPException

    from apis import estudiante_libro as api

    monkeypatch.setattr(api.estudiante_libro_service, "eliminar", lambda est, libro: False)
    with pytest.raises(HTTPException) as error:
        api.eliminar(3, {"id_estudiante": 1})
    assert error.value.status_code == 404


# --- Lectura ----------------------------------------------------------------


def _preparar_lectura(monkeypatch, fila):
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "obtener",
        lambda est, libro, conexion=None, bloquear=False: fila,
    )
    lecturas: list[tuple] = []
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "registrar_lectura",
        lambda est, libro, pagina, segundos, nueva, conexion=None: lecturas.append(
            (pagina, segundos, nueva)
        ),
    )
    copas: list[int] = []
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "sumar_copas",
        lambda est, cantidad, conexion=None: copas.append(cantidad),
    )
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "obtener_por_id",
        lambda est, conexion=None: {"cantidad_copas": 7},
    )
    creados: list[tuple] = []
    monkeypatch.setattr(
        servicio.cuestionario_service,
        "crear_si_falta",
        lambda est, libro, archivo_url, conexion: creados.append((est, libro, archivo_url)),
    )
    monkeypatch.setattr(servicio.cuestionario_service, "existe", lambda est, libro: bool(creados))
    return lecturas, copas, creados, conexion


def _leer(pagina, segundos):
    return servicio.registrar_lectura(1, 3, LecturaCreate(numero_pagina=pagina, segundos=segundos))


def test_pagina_nueva_con_120_segundos_da_una_copa(monkeypatch):
    lecturas, copas, _, conexion = _preparar_lectura(monkeypatch, _fila())
    resultado = _leer(1, 120)
    assert resultado["copas_ganadas"] == 1
    assert resultado["paginas_leidas"] == 1
    assert resultado["copas_totales"] == 7  # stub del saldo tras el commit
    assert lecturas == [(1, 120, True)]
    assert copas == [1]
    assert conexion.commiteada and not conexion.revocada


def test_pagina_nueva_con_119_segundos_no_da_copa(monkeypatch):
    lecturas, copas, _, _ = _preparar_lectura(monkeypatch, _fila())
    resultado = _leer(1, 119)
    assert resultado["copas_ganadas"] == 0
    assert resultado["paginas_leidas"] == 0
    assert resultado["tiempo_lectura"] == 119  # el tiempo si se acumula
    assert lecturas == [(1, 119, False)]
    assert copas == []


def test_pagina_ya_premiada_no_vuelve_a_dar_copa(monkeypatch):
    lecturas, copas, _, _ = _preparar_lectura(monkeypatch, _fila(paginas_leidas=3))
    assert _leer(2, 600)["copas_ganadas"] == 0
    assert lecturas == [(2, 600, False)]
    assert copas == []


def test_saltarse_paginas_no_da_copa(monkeypatch):
    _, copas, _, _ = _preparar_lectura(monkeypatch, _fila(paginas_leidas=1))
    assert _leer(4, 300)["copas_ganadas"] == 0
    assert copas == []


def test_lectura_sin_descarga_activa_es_conflicto(monkeypatch):
    lecturas, _, _, conexion = _preparar_lectura(monkeypatch, _fila(estado_descarga="NO"))
    with pytest.raises(ConflictoDeNegocio, match="Descarga el libro antes"):
        _leer(1, 200)
    assert lecturas == []
    assert conexion.revocada


def test_pagina_fuera_del_libro_es_error(monkeypatch):
    _preparar_lectura(monkeypatch, _fila())
    with pytest.raises(ValueError, match="no existe en este libro"):
        _leer(6, 200)


def test_ultima_pagina_habilita_el_cuestionario(monkeypatch):
    _, _, creados, _ = _preparar_lectura(monkeypatch, _fila(paginas_leidas=4))
    resultado = _leer(5, 130)
    assert creados == [(1, 3, "libro/t.json")]
    assert resultado["cuestionario_disponible"] is True


def test_pagina_intermedia_no_crea_cuestionario(monkeypatch):
    _, _, creados, _ = _preparar_lectura(monkeypatch, _fila(paginas_leidas=1))
    assert _leer(2, 130)["cuestionario_disponible"] is False
    assert creados == []
