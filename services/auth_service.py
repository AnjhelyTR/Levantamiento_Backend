"""Reglas de negocio de autenticacion.

HUE01: el estudiante entra con `dni` (exactamente 8 digitos) y `clave`
(exactamente 8 digitos). HUD01: el docente entra con `correo` de Gmail y
`contrasena`. Ambos reciben un token Bearer de 24 h guardado en `sesion`.
Las claves se guardan con hash PBKDF2 (services/contrasena_service).
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta

from repositories import (
    docente_repository,
    estudiante_repository,
    grado_repository,
    sesion_repository,
)
from schemas.auth import DocenteLogin, DocenteRegistro, EstudianteLogin, EstudianteRegistro
from services import contrasena_service
from services.excepciones import ConflictoDeNegocio, NoAutenticado

TOKEN_VIGENCIA_H = 24
LARGO_DNI = 8
LARGO_CLAVE = 8
# Gestion de cuentas de docente (docente_service): largo minimo, sin mas reglas.
CONTRASENA_DOCENTE_MIN = 6
# Autorregistro del docente (HUD01): 8+ caracteres con mayuscula, minuscula y
# numero. Solo se exige al REGISTRARSE: el login no valida la contrasena, asi
# los docentes que ya tienen una mas simple siguen entrando. El estudiante no
# cambia: conserva su clave de 8 digitos (LARGO_CLAVE).
CONTRASENA_REGISTRO_DOCENTE_MIN = 8
MENSAJE_CONTRASENA_REGISTRO_DOCENTE = (
    f"La contrasena debe tener al menos {CONTRASENA_REGISTRO_DOCENTE_MIN} caracteres, "
    "con una mayuscula, una minuscula y un numero"
)
MENSAJE_REGISTRO_PENDIENTE = "Debes registrarte primero"

TIPO_ESTUDIANTE = "ES"
TIPO_DOCENTE = "DO"
_ROL_POR_TIPO = {TIPO_ESTUDIANTE: "estudiante", TIPO_DOCENTE: "docente"}

_CORREO_GMAIL = re.compile(r"^[a-z0-9._%+-]+@gmail\.com$")


# --- Validaciones compartidas ----------------------------------------------


def validar_dni(dni: str) -> None:
    if len(dni) != LARGO_DNI or not dni.isdigit():
        raise ValueError("El DNI debe tener exactamente 8 digitos")


def validar_clave(clave: str) -> None:
    if len(clave) != LARGO_CLAVE or not clave.isdigit():
        raise ValueError("La clave debe tener exactamente 8 digitos")


def normalizar_correo(correo: str) -> str:
    correo = correo.strip().lower()
    if not _CORREO_GMAIL.match(correo):
        raise ValueError("El correo debe ser una cuenta de Gmail (@gmail.com)")
    return correo


def validar_contrasena_registro_docente(contrasena: str) -> None:
    """Regla del registro del docente: 8+ caracteres, mayuscula, minuscula y numero."""
    cumple = (
        len(contrasena) >= CONTRASENA_REGISTRO_DOCENTE_MIN
        and any(c.isupper() for c in contrasena)
        and any(c.islower() for c in contrasena)
        and any(c in "0123456789" for c in contrasena)
    )
    if not cumple:
        raise ValueError(MENSAJE_CONTRASENA_REGISTRO_DOCENTE)


# --- Sesiones ---------------------------------------------------------------


def _crear_sesion(tipo_usuario: str, id_usuario: int) -> str:
    """Genera un token aleatorio con vigencia de 24 h y lo persiste."""
    token = secrets.token_urlsafe(32)
    expira_en = datetime.now() + timedelta(hours=TOKEN_VIGENCIA_H)
    sesion_repository.crear(token, tipo_usuario, id_usuario, expira_en)
    return token


def _respuesta_estudiante(token: str, estudiante: dict) -> dict:
    return {
        "token": token,
        "rol": "estudiante",
        "id_usuario": estudiante["id_estudiante"],
        "nombres": estudiante["nombres"],
        "apellidos": estudiante["apellidos"],
        "dni": estudiante["dni"],
    }


def _respuesta_docente(token: str, docente: dict) -> dict:
    return {
        "token": token,
        "rol": "docente",
        "id_usuario": docente["id_docente"],
        "nombres": docente["nombres"],
        "apellidos": docente["apellidos"],
        "correo": docente["correo"],
    }


# --- Estudiante (HUE01) -----------------------------------------------------


def registrar_estudiante(payload: EstudianteRegistro) -> dict:
    validar_dni(payload.dni)
    validar_clave(payload.clave)
    if not grado_repository.existe_activo(payload.id_grado):
        raise ValueError("El grado indicado no existe")

    existente = estudiante_repository.obtener_para_login(payload.dni)
    if existente is not None:
        return _completar_registro_importado(existente, payload)

    estudiante = estudiante_repository.crear(
        {
            "dni": payload.dni,
            "nombres": payload.nombres.strip(),
            "apellidos": payload.apellidos.strip(),
            "fecha_nacimiento": payload.fecha_nacimiento,
            "clave": contrasena_service.hashear(payload.clave),
            "id_docente": None,
            "id_grado": payload.id_grado,
        }
    )
    token = _crear_sesion(TIPO_ESTUDIANTE, estudiante["id_estudiante"])
    return _respuesta_estudiante(token, estudiante)


def _completar_registro_importado(existente: dict, payload: EstudianteRegistro) -> dict:
    """El DNI ya existe: solo se completa si un docente lo importo sin clave.

    Se conservan nombres, apellidos, grado y docente que cargo el docente; el
    registro aporta la clave (y la fecha de nacimiento si la trae). Nunca crea
    un segundo estudiante con el mismo DNI.
    """
    if existente.get("clave"):
        raise ConflictoDeNegocio("Ya existe una cuenta con ese DNI")
    if existente.get("estado") != "AC":
        raise ConflictoDeNegocio("Tu cuenta esta desactivada. Consulta a tu docente.")

    completado = estudiante_repository.completar_registro(
        existente["id_estudiante"],
        contrasena_service.hashear(payload.clave),
        payload.fecha_nacimiento,
    )
    if not completado:  # otro registro la completo justo antes
        raise ConflictoDeNegocio("Ya existe una cuenta con ese DNI")

    token = _crear_sesion(TIPO_ESTUDIANTE, existente["id_estudiante"])
    return _respuesta_estudiante(token, existente)


def iniciar_sesion_estudiante(payload: EstudianteLogin) -> dict:
    validar_dni(payload.dni)
    validar_clave(payload.clave)

    estudiante = estudiante_repository.obtener_para_login(payload.dni)
    if estudiante is not None and not estudiante.get("clave"):
        # Importado por un docente: aun no creo su clave.
        raise NoAutenticado(MENSAJE_REGISTRO_PENDIENTE)
    if estudiante is None or not contrasena_service.verificar(
        payload.clave, estudiante.get("clave")
    ):
        # Mensaje generico a proposito: no revela cual dato fallo.
        raise NoAutenticado("DNI o clave incorrectos")
    if estudiante.get("estado") != "AC":
        raise NoAutenticado("Tu cuenta esta desactivada. Consulta a tu docente.")

    sesion_repository.eliminar_expiradas()
    token = _crear_sesion(TIPO_ESTUDIANTE, estudiante["id_estudiante"])
    return _respuesta_estudiante(token, estudiante)


# --- Docente (HUD01) --------------------------------------------------------


def registrar_docente(payload: DocenteRegistro) -> dict:
    correo = normalizar_correo(payload.correo)
    validar_contrasena_registro_docente(payload.contrasena)
    if docente_repository.existe_correo(correo):
        raise ConflictoDeNegocio("Ya existe una cuenta con ese correo")
    if payload.id_institucion is None:
        raise ValueError("La institucion educativa es obligatoria")
    if not docente_repository.existe_institucion(payload.id_institucion):
        raise ValueError(f"La institucion educativa con id {payload.id_institucion} no existe")

    docente = docente_repository.crear(
        {
            "nombres": payload.nombres.strip(),
            "apellidos": payload.apellidos.strip(),
            "correo": correo,
            "contrasena": contrasena_service.hashear(payload.contrasena),
            "id_institucion": payload.id_institucion,
        }
    )
    token = _crear_sesion(TIPO_DOCENTE, docente["id_docente"])
    return _respuesta_docente(token, docente)


def iniciar_sesion_docente(payload: DocenteLogin) -> dict:
    correo = payload.correo.strip().lower()
    docente = docente_repository.obtener_para_login(correo)
    if docente is None or not contrasena_service.verificar(
        payload.contrasena, docente.get("contrasena")
    ):
        raise NoAutenticado("Correo o contrasena incorrectos")
    if docente.get("estado") != "AC":
        raise NoAutenticado("Tu cuenta esta desactivada.")

    sesion_repository.eliminar_expiradas()
    token = _crear_sesion(TIPO_DOCENTE, docente["id_docente"])
    return _respuesta_docente(token, docente)


# --- Token ------------------------------------------------------------------


def cerrar_sesion(token: str) -> None:
    """Invalida el token de inmediato (logout)."""
    sesion_repository.eliminar_por_token(token)


def obtener_usuario(token: str | None) -> dict | None:
    """Usuario activo detras del token, o None si falta, vencio o esta inactivo.

    El dict incluye `rol` ('estudiante' | 'docente'), `id_usuario`, `token` y
    las columnas de la tabla correspondiente (sin la clave).
    """
    if not token:
        return None
    sesion = sesion_repository.buscar_por_token(token)
    if sesion is None:
        return None
    if sesion["expira_en"] <= datetime.now():
        sesion_repository.eliminar_por_token(token)
        return None

    tipo = sesion["tipo_usuario"]
    if tipo == TIPO_ESTUDIANTE:
        usuario = estudiante_repository.obtener_por_id(sesion["id_usuario"])
    elif tipo == TIPO_DOCENTE:
        usuario = docente_repository.obtener_por_id(sesion["id_usuario"])
    else:
        usuario = None
    if usuario is None or usuario.get("estado") != "AC":
        return None

    return {
        **usuario,
        "rol": _ROL_POR_TIPO[tipo],
        "id_usuario": sesion["id_usuario"],
        "token": token,
    }


def extraer_token(authorization: str | None) -> str | None:
    """Extrae el token de la cabecera 'Bearer <token>'; None si no es valida."""
    if not authorization:
        return None
    partes = authorization.split(" ", 1)
    if len(partes) != 2 or partes[0].strip().lower() != "bearer":
        return None
    return partes[1].strip() or None
