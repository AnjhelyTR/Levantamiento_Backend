"""Reglas de negocio de `docente`: gestion de cuentas de docentes.

Reutiliza las validaciones de `auth_service` (correo Gmail, largo minimo de la
contrasena) y el hash PBKDF2 de `contrasena_service`, de modo que un docente
creado o editado aqui puede iniciar sesion con el mismo login (HUD01).
"""

from __future__ import annotations

from repositories import docente_repository
from schemas.docente import DocenteCreate, DocenteUpdate
from services import auth_service, contrasena_service
from services.excepciones import ConflictoDeNegocio

ESTADOS = ("AC", "IN")


def _validar_contrasena(contrasena: str) -> None:
    minimo = auth_service.CONTRASENA_DOCENTE_MIN
    if len(contrasena) < minimo:
        raise ValueError(f"La contrasena debe tener al menos {minimo} caracteres")


def _validar_institucion(id_institucion: int | None, obligatoria: bool = False) -> None:
    if id_institucion is None:
        if obligatoria:
            raise ValueError("La institucion educativa es obligatoria")
        return
    if not docente_repository.existe_institucion(id_institucion):
        raise ValueError(f"La institucion educativa con id {id_institucion} no existe")


def _validar_texto(valor: str, campo: str) -> str:
    valor = valor.strip()
    if not valor:
        raise ValueError(f"{campo} es obligatorio")
    return valor


def listar(estado: str | None = None) -> list[dict]:
    if estado is not None and estado not in ESTADOS:
        raise ValueError("El estado debe ser AC o IN")
    return docente_repository.listar(estado)


def obtener(id_docente: int) -> dict | None:
    return docente_repository.obtener_por_id(id_docente)


def crear(payload: DocenteCreate) -> dict:
    nombres = _validar_texto(payload.nombres, "Los nombres")
    apellidos = _validar_texto(payload.apellidos, "Los apellidos")
    correo = auth_service.normalizar_correo(payload.correo)
    _validar_contrasena(payload.contrasena)
    if docente_repository.existe_correo(correo):
        raise ConflictoDeNegocio("Ya existe una cuenta con ese correo")
    _validar_institucion(payload.id_institucion, obligatoria=True)

    return docente_repository.crear(
        {
            "nombres": nombres,
            "apellidos": apellidos,
            "correo": correo,
            "contrasena": contrasena_service.hashear(payload.contrasena),
            "id_institucion": payload.id_institucion,
        }
    )


def actualizar(id_docente: int, payload: DocenteUpdate) -> dict | None:
    if docente_repository.obtener_por_id(id_docente) is None:
        return None

    cambios: dict = {}
    if payload.nombres is not None:
        cambios["nombres"] = _validar_texto(payload.nombres, "Los nombres")
    if payload.apellidos is not None:
        cambios["apellidos"] = _validar_texto(payload.apellidos, "Los apellidos")
    if payload.correo is not None:
        correo = auth_service.normalizar_correo(payload.correo)
        duplicado = docente_repository.obtener_por_correo(correo)
        if duplicado is not None and duplicado["id_docente"] != id_docente:
            raise ConflictoDeNegocio("Ya existe una cuenta con ese correo")
        cambios["correo"] = correo
    if payload.contrasena is not None:
        _validar_contrasena(payload.contrasena)
        cambios["contrasena"] = contrasena_service.hashear(payload.contrasena)
    if payload.estado is not None:
        if payload.estado not in ESTADOS:
            raise ValueError("El estado debe ser AC o IN")
        cambios["estado"] = payload.estado
    if payload.id_institucion is not None:
        _validar_institucion(payload.id_institucion)
        cambios["id_institucion"] = payload.id_institucion

    return docente_repository.actualizar(id_docente, cambios)


def eliminar(id_docente: int) -> bool:
    """Borra el docente. Devuelve False si no existe.

    Si todavia tiene estudiantes asignados no borra nada y responde 409 pidiendo
    desvincularlos primero. Que sea la cuenta propia lo comprueba la API.
    """
    if docente_repository.obtener_por_id(id_docente) is None:
        return False
    if docente_repository.contar_estudiantes(id_docente) > 0:
        raise ConflictoDeNegocio(
            "No puedes eliminar tu cuenta mientras tengas estudiantes asignados. "
            "Desvincúlalos primero."
        )
    return docente_repository.eliminar(id_docente)
