"""Pruebas de autenticacion (HUE01 estudiante, HUD01 docente)."""

from datetime import date, datetime, timedelta

import pytest

from schemas.auth import DocenteLogin, DocenteRegistro, EstudianteLogin, EstudianteRegistro
from services import auth_service as servicio
from services import contrasena_service, estudiante_service
from services.excepciones import ConflictoDeNegocio, NoAutenticado

CLAVE = "12345678"
CONTRASENA_DOCENTE = "Secreta1x"  # cumple la regla del registro del docente


def _registro(**cambios) -> EstudianteRegistro:
    datos = {"dni": "44556677", "nombres": "Ana", "apellidos": "Perez", "clave": CLAVE, "id_grado": 1}
    datos.update(cambios)
    return EstudianteRegistro(**datos)


def _preparar(monkeypatch, existente=None, existe_correo=False):
    """`existente`: fila que devuelve `obtener_para_login` (None = DNI libre)."""
    monkeypatch.setattr(servicio.grado_repository, "existe_activo", lambda id_grado: id_grado == 1)
    monkeypatch.setattr(servicio.estudiante_repository, "obtener_para_login", lambda dni: existente)
    monkeypatch.setattr(servicio.docente_repository, "existe_correo", lambda correo: existe_correo)
    monkeypatch.setattr(
        servicio.docente_repository, "existe_institucion", lambda id_institucion: id_institucion == 1
    )
    creados: list[dict] = []
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "crear",
        lambda datos: creados.append(datos) or {**datos, "id_estudiante": 9},
    )
    monkeypatch.setattr(
        servicio.docente_repository,
        "crear",
        lambda datos: creados.append(datos) or {**datos, "id_docente": 4},
    )
    sesiones: list[tuple] = []
    monkeypatch.setattr(
        servicio.sesion_repository,
        "crear",
        lambda token, tipo, id_usuario, expira_en: sesiones.append((tipo, id_usuario)),
    )
    monkeypatch.setattr(servicio.sesion_repository, "eliminar_expiradas", lambda: 0)
    return creados, sesiones


# --- Estudiante -------------------------------------------------------------


def test_registro_guarda_la_clave_con_hash_y_abre_sesion(monkeypatch):
    creados, sesiones = _preparar(monkeypatch)
    respuesta = servicio.registrar_estudiante(_registro())
    assert respuesta["rol"] == "estudiante" and respuesta["id_usuario"] == 9
    assert creados[0]["clave"] != CLAVE
    assert contrasena_service.verificar(CLAVE, creados[0]["clave"])
    assert sesiones == [("ES", 9)]


@pytest.mark.parametrize("dni", ["1234567", "123456789", "1234567a"])
def test_dni_debe_tener_8_digitos(monkeypatch, dni):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="exactamente 8 digitos"):
        servicio.registrar_estudiante(_registro(dni=dni))


@pytest.mark.parametrize("clave", ["1234", "123456789", "abcdefgh"])
def test_clave_debe_tener_8_digitos(monkeypatch, clave):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="clave debe tener exactamente 8 digitos"):
        servicio.registrar_estudiante(_registro(clave=clave))


def test_dni_repetido_es_conflicto(monkeypatch):
    creados, _ = _preparar(monkeypatch, existente=_fila_estudiante())
    with pytest.raises(ConflictoDeNegocio, match="Ya existe una cuenta con ese DNI"):
        servicio.registrar_estudiante(_registro())
    assert creados == []


# --- Registro de un estudiante importado por un docente (clave vacia) -------


def _fila_importada(**cambios) -> dict:
    return {**_fila_estudiante(), "clave": "", **cambios}


def _espiar_completar(monkeypatch, resultado=True):
    llamadas: list[tuple] = []

    def completar(id_estudiante, clave_hash, fecha_nacimiento):
        llamadas.append((id_estudiante, clave_hash, fecha_nacimiento))
        return resultado

    monkeypatch.setattr(servicio.estudiante_repository, "completar_registro", completar)
    return llamadas


def test_registro_de_importado_completa_la_clave_sin_duplicar(monkeypatch):
    creados, sesiones = _preparar(monkeypatch, existente=_fila_importada())
    llamadas = _espiar_completar(monkeypatch)

    respuesta = servicio.registrar_estudiante(_registro(fecha_nacimiento=date(2016, 5, 4)))

    assert creados == []  # no se crea otro estudiante
    id_estudiante, clave_hash, fecha = llamadas[0]
    assert id_estudiante == 9 and fecha == date(2016, 5, 4)
    assert clave_hash != CLAVE and contrasena_service.verificar(CLAVE, clave_hash)
    assert respuesta["rol"] == "estudiante" and respuesta["id_usuario"] == 9
    assert respuesta["nombres"] == "Ana"  # se conservan los datos del docente
    assert sesiones == [("ES", 9)]


def test_registro_de_importado_perdido_en_carrera_es_conflicto(monkeypatch):
    creados, sesiones = _preparar(monkeypatch, existente=_fila_importada())
    _espiar_completar(monkeypatch, resultado=False)
    with pytest.raises(ConflictoDeNegocio, match="Ya existe una cuenta con ese DNI"):
        servicio.registrar_estudiante(_registro())
    assert creados == [] and sesiones == []


def test_registro_de_importado_inactivo_se_rechaza(monkeypatch):
    _, sesiones = _preparar(monkeypatch, existente=_fila_importada(estado="IN"))
    llamadas = _espiar_completar(monkeypatch)
    with pytest.raises(ConflictoDeNegocio, match="desactivada"):
        servicio.registrar_estudiante(_registro())
    assert llamadas == [] and sesiones == []


def test_registro_con_dni_nuevo_crea_normalmente(monkeypatch):
    creados, _ = _preparar(monkeypatch, existente=None)
    llamadas = _espiar_completar(monkeypatch)
    servicio.registrar_estudiante(_registro())
    assert len(creados) == 1 and llamadas == []


def test_grado_inexistente_es_error(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="grado indicado no existe"):
        servicio.registrar_estudiante(_registro(id_grado=99))


def _login_estudiante(monkeypatch, fila):
    _, sesiones = _preparar(monkeypatch)
    monkeypatch.setattr(servicio.estudiante_repository, "obtener_para_login", lambda dni: fila)
    return sesiones


def _fila_estudiante(estado="AC") -> dict:
    return {
        "id_estudiante": 9,
        "dni": "44556677",
        "nombres": "Ana",
        "apellidos": "Perez",
        "clave": contrasena_service.hashear(CLAVE),
        "estado": estado,
    }


def test_login_correcto_abre_sesion(monkeypatch):
    sesiones = _login_estudiante(monkeypatch, _fila_estudiante())
    respuesta = servicio.iniciar_sesion_estudiante(EstudianteLogin(dni="44556677", clave=CLAVE))
    assert respuesta["token"] and respuesta["dni"] == "44556677"
    assert sesiones == [("ES", 9)]


def test_login_con_clave_incorrecta_da_mensaje_generico(monkeypatch):
    sesiones = _login_estudiante(monkeypatch, _fila_estudiante())
    with pytest.raises(NoAutenticado, match="DNI o clave incorrectos"):
        servicio.iniciar_sesion_estudiante(EstudianteLogin(dni="44556677", clave="87654321"))
    assert sesiones == []


def test_login_con_dni_inexistente_da_el_mismo_mensaje(monkeypatch):
    _login_estudiante(monkeypatch, None)
    with pytest.raises(NoAutenticado, match="DNI o clave incorrectos"):
        servicio.iniciar_sesion_estudiante(EstudianteLogin(dni="44556677", clave=CLAVE))


@pytest.mark.parametrize("clave_guardada", ["", None])
def test_login_de_estudiante_importado_sin_clave_pide_registrarse(monkeypatch, clave_guardada):
    sesiones = _login_estudiante(monkeypatch, {**_fila_estudiante(), "clave": clave_guardada})
    with pytest.raises(NoAutenticado, match="Debes registrarte primero"):
        servicio.iniciar_sesion_estudiante(EstudianteLogin(dni="44556677", clave=CLAVE))
    assert sesiones == []


def test_login_de_cuenta_inactiva_se_rechaza(monkeypatch):
    sesiones = _login_estudiante(monkeypatch, _fila_estudiante(estado="IN"))
    with pytest.raises(NoAutenticado, match="desactivada"):
        servicio.iniciar_sesion_estudiante(EstudianteLogin(dni="44556677", clave=CLAVE))
    assert sesiones == []


# --- Docente ----------------------------------------------------------------


def _docente(**cambios) -> DocenteRegistro:
    datos = {"nombres": "Luz", "apellidos": "Rojas", "correo": "Luz.Rojas@Gmail.com", "contrasena": CONTRASENA_DOCENTE, "id_institucion": 1}
    datos.update(cambios)
    return DocenteRegistro(**datos)


def test_registro_docente_exige_institucion(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="institucion"):
        servicio.registrar_docente(_docente(id_institucion=None))


def test_registro_docente_normaliza_el_correo(monkeypatch):
    creados, sesiones = _preparar(monkeypatch)
    respuesta = servicio.registrar_docente(_docente())
    assert respuesta["rol"] == "docente"
    assert creados[0]["correo"] == "luz.rojas@gmail.com"
    assert contrasena_service.verificar(CONTRASENA_DOCENTE, creados[0]["contrasena"])
    assert sesiones == [("DO", 4)]


# --- Regla de contrasena SOLO en el registro del docente --------------------


@pytest.mark.parametrize(
    "contrasena",
    [
        "Abc1",  # muy corta
        "Abcdef1",  # 7 caracteres
        "abcdefg1",  # sin mayuscula
        "ABCDEFG1",  # sin minuscula
        "Abcdefgh",  # sin numero
        "12345678",  # solo numeros
        "secreta1",  # la contrasena que antes bastaba (6+ caracteres)
        "        ",  # 8 espacios
    ],
)
def test_registro_docente_rechaza_contrasenas_debiles(monkeypatch, contrasena):
    creados, sesiones = _preparar(monkeypatch)
    with pytest.raises(ValueError, match="mayuscula, una minuscula y un numero"):
        servicio.registrar_docente(_docente(contrasena=contrasena))
    assert creados == [] and sesiones == []


@pytest.mark.parametrize("contrasena", ["Abcdefg1", "Secreta123", "Ñandu2024x", "Pa55word!", "aB3" + "x" * 30])
def test_registro_docente_acepta_contrasenas_que_cumplen_la_regla(monkeypatch, contrasena):
    creados, _ = _preparar(monkeypatch)
    servicio.registrar_docente(_docente(contrasena=contrasena))
    assert contrasena_service.verificar(contrasena, creados[0]["contrasena"])


def test_el_mensaje_de_la_regla_dice_que_pide(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError) as error:
        servicio.registrar_docente(_docente(contrasena="abc"))
    assert str(error.value) == (
        "La contrasena debe tener al menos 8 caracteres, con una mayuscula, una minuscula y un numero"
    )


def test_el_login_del_docente_no_aplica_la_regla(monkeypatch):
    # Un docente con una contrasena simple (de antes de la regla) sigue entrando.
    _, sesiones = _preparar(monkeypatch)
    simple = "secreta1"
    monkeypatch.setattr(
        servicio.docente_repository,
        "obtener_para_login",
        lambda correo: {
            "id_docente": 4,
            "nombres": "Luz",
            "apellidos": "Rojas",
            "correo": correo,
            "contrasena": contrasena_service.hashear(simple),
            "estado": "AC",
        },
    )
    respuesta = servicio.iniciar_sesion_docente(DocenteLogin(correo="luz@gmail.com", contrasena=simple))
    assert respuesta["rol"] == "docente"
    assert sesiones == [("DO", 4)]


def test_la_gestion_de_docentes_conserva_su_regla_de_6_caracteres():
    # docente_service sigue usando CONTRASENA_DOCENTE_MIN: la regla nueva es solo del registro.
    assert servicio.CONTRASENA_DOCENTE_MIN == 6
    assert servicio.CONTRASENA_REGISTRO_DOCENTE_MIN == 8


def test_la_clave_del_estudiante_sigue_siendo_de_8_digitos(monkeypatch):
    _preparar(monkeypatch)
    for invalida in ("Abcdefg1", "1234567", "123456789", "abcdefgh"):
        with pytest.raises(ValueError, match="clave debe tener exactamente 8 digitos"):
            servicio.registrar_estudiante(_registro(clave=invalida))
    creados, _ = _preparar(monkeypatch)
    servicio.registrar_estudiante(_registro(clave="12345678"))
    assert len(creados) == 1


@pytest.mark.parametrize("correo", ["luz@hotmail.com", "luz@gmail.com.pe", "sin-arroba", "@gmail.com"])
def test_correo_debe_ser_gmail(monkeypatch, correo):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="Gmail"):
        servicio.registrar_docente(_docente(correo=correo))


def test_correo_repetido_es_conflicto(monkeypatch):
    _preparar(monkeypatch, existe_correo=True)
    with pytest.raises(ConflictoDeNegocio, match="Ya existe una cuenta con ese correo"):
        servicio.registrar_docente(_docente())


def test_login_docente_incorrecto_da_mensaje_generico(monkeypatch):
    _preparar(monkeypatch)
    monkeypatch.setattr(servicio.docente_repository, "obtener_para_login", lambda correo: None)
    with pytest.raises(NoAutenticado, match="Correo o contrasena incorrectos"):
        servicio.iniciar_sesion_docente(DocenteLogin(correo="luz@gmail.com", contrasena="x"))


# --- Token ------------------------------------------------------------------


def _sesion(monkeypatch, tipo="ES", vence_en_horas=1, estado="AC"):
    eliminados: list[str] = []
    monkeypatch.setattr(
        servicio.sesion_repository,
        "buscar_por_token",
        lambda token: {
            "tipo_usuario": tipo,
            "id_usuario": 9,
            "expira_en": datetime.now() + timedelta(hours=vence_en_horas),
        },
    )
    monkeypatch.setattr(
        servicio.sesion_repository, "eliminar_por_token", lambda token: eliminados.append(token)
    )
    monkeypatch.setattr(
        servicio.estudiante_repository,
        "obtener_por_id",
        lambda id_estudiante: {"id_estudiante": id_estudiante, "estado": estado},
    )
    monkeypatch.setattr(
        servicio.docente_repository,
        "obtener_por_id",
        lambda id_docente: {"id_docente": id_docente, "estado": estado},
    )
    return eliminados


def test_token_valido_devuelve_al_estudiante(monkeypatch):
    _sesion(monkeypatch)
    usuario = servicio.obtener_usuario("abc")
    assert usuario["rol"] == "estudiante" and usuario["id_estudiante"] == 9


def test_token_de_docente_devuelve_rol_docente(monkeypatch):
    _sesion(monkeypatch, tipo="DO")
    usuario = servicio.obtener_usuario("abc")
    assert usuario["rol"] == "docente" and usuario["id_docente"] == 9


def test_token_vencido_se_elimina(monkeypatch):
    eliminados = _sesion(monkeypatch, vence_en_horas=-1)
    assert servicio.obtener_usuario("abc") is None
    assert eliminados == ["abc"]


def test_token_de_cuenta_inactiva_no_sirve(monkeypatch):
    _sesion(monkeypatch, estado="IN")
    assert servicio.obtener_usuario("abc") is None


def test_sin_token_no_hay_usuario():
    assert servicio.obtener_usuario(None) is None


@pytest.mark.parametrize(
    ("cabecera", "esperado"),
    [("Bearer abc", "abc"), ("bearer  abc ", "abc"), ("Basic abc", None), ("abc", None), (None, None)],
)
def test_extraer_token(cabecera, esperado):
    assert servicio.extraer_token(cabecera) == esperado


# --- Edad -------------------------------------------------------------------


def test_edad_cuenta_anos_cumplidos():
    hoy = date(2026, 11, 16)
    assert estudiante_service.calcular_edad(date(2016, 11, 16), hoy) == 10
    assert estudiante_service.calcular_edad(date(2016, 11, 17), hoy) == 9
    assert estudiante_service.calcular_edad(None, hoy) is None
