"""Pruebas del cuestionario (HUE06/08): +5 copas solo la primera vez."""

import pytest

from services import cuestionario_service as servicio
from services.excepciones import ConflictoDeNegocio
from tests.conftest import ConexionFalsa

_PREGUNTAS = [
    {
        "id_pregunta": 1,
        "orden": 1,
        "enunciado": "P1",
        "opciones": [
            {"id_opcion": 10, "texto": "a", "es_correcta": 1},
            {"id_opcion": 11, "texto": "b", "es_correcta": 0},
        ],
    },
    {
        "id_pregunta": 2,
        "orden": 2,
        "enunciado": "P2",
        "opciones": [
            {"id_opcion": 20, "texto": "a", "es_correcta": 0},
            {"id_opcion": 21, "texto": "b", "es_correcta": 1},
        ],
    },
]

_CORRECTAS = [{"id_pregunta": 1, "id_opcion": 10}, {"id_pregunta": 2, "id_opcion": 21}]


def _preparar(monkeypatch, intentos=0, dueno=1):
    monkeypatch.setattr(servicio.seguimiento_repository,"registrar_resultado",lambda *args: None)
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    cuestionario = {
        "id_cuestionario": 7,
        "id_estudiante": dueno,
        "id_libro": 3,
        "titulo": "Q",
        "intentos": intentos,
    }
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "obtener",
        lambda id_c, conexion=None, bloquear=False: cuestionario,
    )
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "obtener_por_libro",
        lambda est, libro, conexion=None: cuestionario,
    )
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "listar_preguntas",
        lambda id_c, conexion=None: [dict(p) for p in _PREGUNTAS],
    )
    intentos_sumados: list[int] = []
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "sumar_intento",
        lambda id_c, conexion=None: intentos_sumados.append(id_c),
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
        lambda est, conexion=None: {"cantidad_copas": 12},
    )
    terminados: list[tuple] = []
    monkeypatch.setattr(
        servicio.estudiante_libro_repository,
        "marcar_terminado",
        lambda est, libro, conexion=None: terminados.append((est, libro)),
    )
    monkeypatch.setattr(
        servicio.libro_repository, "obtener", lambda est, libro: {"id_libro": libro}
    )
    return intentos_sumados, copas, terminados, conexion


def test_primera_vez_da_cinco_copas_y_termina_el_libro(monkeypatch):
    intentos, copas, terminados, conexion = _preparar(monkeypatch, intentos=0)
    resultado = servicio.responder(1, 7, _CORRECTAS)

    assert resultado["aciertos"] == 2
    assert resultado["total"] == 2
    assert resultado["copas_ganadas"] == 5
    assert resultado["intentos"] == 1
    assert resultado["copas_totales"] == 12  # stub del saldo tras el commit
    assert intentos == [7]
    assert copas == [5]
    assert terminados == [(1, 3)]
    assert conexion.commiteada and not conexion.revocada


def test_reintento_no_da_copas(monkeypatch):
    intentos, copas, _, _ = _preparar(monkeypatch, intentos=1)
    resultado = servicio.responder(1, 7, _CORRECTAS)
    assert resultado["copas_ganadas"] == 0
    assert resultado["intentos"] == 2
    assert intentos == [7]  # el intento si se cuenta
    assert copas == []


def test_eliminar_y_volver_a_descargar_no_repite_las_cinco_copas(monkeypatch):
    """Ciclo completo: responder, quitar el libro, descargarlo y responder otra vez."""
    from services import estudiante_libro_service as libros

    intentos_previos, copas, _, _ = _preparar(monkeypatch, intentos=0)
    cuestionario = servicio.cuestionario_repository.obtener(7)

    # El intento se persiste: el segundo `responder` ve intentos=1.
    def sumar_intento(id_c, conexion=None):
        cuestionario["intentos"] += 1

    monkeypatch.setattr(servicio.cuestionario_repository, "sumar_intento", sumar_intento)

    assert servicio.responder(1, 7, _CORRECTAS)["copas_ganadas"] == 5

    # Quitar y volver a bajar el libro NO toca el cuestionario ni las copas.
    monkeypatch.setattr(
        libros.estudiante_libro_repository, "eliminar_descarga", lambda est, libro: True
    )
    monkeypatch.setattr(libros.estudiante_libro_repository, "activar_descarga", lambda *a, **k: None)
    monkeypatch.setattr(libros.estudiante_repository, "bloquear", lambda est, con: None)
    monkeypatch.setattr(
        libros.estudiante_libro_repository,
        "obtener",
        lambda est, libro, conexion=None, bloquear=False: {"estado_descarga": "NO"},
    )
    monkeypatch.setattr(
        libros.estudiante_libro_repository, "contar_descargas_activas", lambda est, con=None: 0
    )
    monkeypatch.setattr(libros.libro_repository, "obtener", lambda est, libro: {"id_libro": libro})
    assert libros.eliminar(1, 3) is True
    libros.descargar(1, 3)

    segundo = servicio.responder(1, 7, _CORRECTAS)
    assert segundo["copas_ganadas"] == 0
    assert cuestionario["intentos"] == 2  # los dos intentos quedaron contados
    assert copas == [5]  # solo el primer intento sumo copas


def test_el_premio_es_por_completar_no_por_la_nota(monkeypatch):
    _, copas, _, _ = _preparar(monkeypatch)
    resultado = servicio.responder(
        1, 7, [{"id_pregunta": 1, "id_opcion": 11}, {"id_pregunta": 2, "id_opcion": 20}]
    )
    assert resultado["aciertos"] == 0
    assert copas == [5]


def test_pregunta_sin_responder_cuenta_como_incorrecta(monkeypatch):
    _preparar(monkeypatch)
    resultado = servicio.responder(1, 7, [_CORRECTAS[0]])
    assert (resultado["aciertos"], resultado["total"]) == (1, 2)


def test_pregunta_de_otro_cuestionario_es_conflicto(monkeypatch):
    _, copas, _, conexion = _preparar(monkeypatch)
    with pytest.raises(ConflictoDeNegocio, match="no pertenece a este cuestionario"):
        servicio.responder(1, 7, [{"id_pregunta": 99, "id_opcion": 10}])
    assert copas == []
    assert conexion.revocada


def test_opcion_de_otra_pregunta_es_conflicto(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ConflictoDeNegocio, match="no pertenece a esa pregunta"):
        servicio.responder(1, 7, [{"id_pregunta": 1, "id_opcion": 21}])


def test_cuestionario_de_otro_estudiante_devuelve_none(monkeypatch):
    _, copas, _, _ = _preparar(monkeypatch, dueno=2)
    assert servicio.responder(1, 7, _CORRECTAS) is None
    assert copas == []


def test_ver_el_cuestionario_no_incluye_la_respuesta_correcta(monkeypatch):
    _preparar(monkeypatch)
    cuestionario = servicio.obtener_de_libro(1, 3)
    assert cuestionario["total"] == 2
    assert all(
        "es_correcta" not in opcion
        for pregunta in cuestionario["preguntas"]
        for opcion in pregunta["opciones"]
    )


def test_libro_sin_terminar_no_tiene_cuestionario(monkeypatch):
    _preparar(monkeypatch)
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "obtener_por_libro",
        lambda est, libro, conexion=None: None,
    )
    with pytest.raises(ConflictoDeNegocio, match="Termina el libro"):
        servicio.obtener_de_libro(1, 3)


def test_crear_si_falta_copia_las_preguntas_del_archivo(monkeypatch):
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "obtener_por_libro",
        lambda est, libro, conexion=None: None,
    )
    archivo = {
        "cuestionario": {
            "titulo": "Q",
            "preguntas": [
                {"enunciado": "P", "opciones": [{"texto": "a", "es_correcta": True}, {"texto": "b"}]},
                {"enunciado": "sin opciones suficientes", "opciones": [{"texto": "a"}]},
            ],
        }
    }
    monkeypatch.setattr(servicio.archivo_libro_repository, "leer", lambda url: archivo)
    creados: list[tuple] = []
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "crear",
        lambda est, libro, titulo, preguntas, conexion: creados.append((titulo, preguntas)),
    )

    assert servicio.crear_si_falta(1, 3, "libro/t.json", ConexionFalsa()) is True
    titulo, preguntas = creados[0]
    assert titulo == "Q"
    assert len(preguntas) == 1  # la pregunta con una sola opcion se descarta
    assert preguntas[0]["opciones"][1] == {"texto": "b", "es_correcta": False}


def test_crear_si_falta_no_duplica(monkeypatch):
    monkeypatch.setattr(
        servicio.cuestionario_repository,
        "obtener_por_libro",
        lambda est, libro, conexion=None: {"id_cuestionario": 7},
    )
    assert servicio.crear_si_falta(1, 3, "libro/t.json", ConexionFalsa()) is False
