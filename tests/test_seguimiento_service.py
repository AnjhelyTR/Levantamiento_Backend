import pytest
from services import seguimiento_service as servicio
from services import cuestionario_service
from tests.test_cuestionario_service import _preparar, _CORRECTAS


@pytest.mark.parametrize('aciertos,total,nota,nivel',[
    (0,20,0,'bajo'), (10,20,10,'bajo'), (11,20,11,'intermedio'),
    (15,20,15,'intermedio'), (16,20,16,'alto'), (20,20,20,'alto'),
    (2,3,13.33,'intermedio'),
])
def test_nota_y_limites(aciertos,total,nota,nivel):
    assert servicio.calificar(aciertos,total) == {'nota':nota,'nivel':nivel}


@pytest.mark.parametrize('aciertos,total', [(0,0),(-1,5),(6,5)])
def test_puntajes_invalidos(aciertos,total):
    with pytest.raises(ValueError):
        servicio.calificar(aciertos,total)


@pytest.mark.parametrize('leidas,total,esperado',[(0,0,0),(3,10,30),(10,10,100),(12,10,100)])
def test_avance_acotado(leidas,total,esperado):
    assert servicio.avance({'paginas_leidas':leidas,'paginas_totales':total,'libros_iniciados':1})['porcentaje_avance'] == esperado


def test_resultado_participa_en_transaccion_y_reintento_conserva_nota(monkeypatch):
    _,copas,_,conexion = _preparar(monkeypatch,intentos=2)
    registros = []
    monkeypatch.setattr(cuestionario_service.seguimiento_repository,'registrar_resultado',
        lambda *args: registros.append(args))
    resultado=cuestionario_service.responder(1,7,[_CORRECTAS[0]])
    assert registros == [(7,3,1,2,conexion)]
    assert resultado['nota'] == 10 and resultado['nivel'] == 'bajo'
    assert copas == [] and conexion.commiteada


def test_fallo_al_notificar_revierte_el_intento_y_las_copas(monkeypatch):
    intentos,copas,_,conexion = _preparar(monkeypatch)
    def fallar(*args):
        raise RuntimeError('No se pudo persistir el resultado')
    monkeypatch.setattr(cuestionario_service.seguimiento_repository,'registrar_resultado',fallar)
    with pytest.raises(RuntimeError):
        cuestionario_service.responder(1,7,_CORRECTAS)
    assert conexion.revocada and intentos == [] and copas == []
