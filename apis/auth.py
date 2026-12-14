"""Endpoints de autenticacion (HUE01 estudiante, HUD01 docente) y dependencias Bearer."""

from fastapi import APIRouter, Depends, Header, HTTPException, status

from schemas.auth import (
    AuthOut,
    DocenteLogin,
    DocenteRegistro,
    EstudianteLogin,
    EstudianteRegistro,
)
from services import auth_service

router = APIRouter(prefix="/api/auth", tags=["autenticacion"])

MENSAJE_401 = "Debes iniciar sesión"
MENSAJE_403_ESTUDIANTE = "Requiere una cuenta de estudiante"
MENSAJE_403_DOCENTE = "Requiere una cuenta de docente"


def get_usuario_actual(authorization: str | None = Header(default=None)) -> dict:
    """Valida el token contra `sesion` (401 si falta, es invalido o vencio)."""
    usuario = auth_service.obtener_usuario(auth_service.extraer_token(authorization))
    if usuario is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=MENSAJE_401)
    return usuario


def get_estudiante(usuario: dict = Depends(get_usuario_actual)) -> dict:
    """Rutas del estudiante: 403 si el token es de un docente."""
    if usuario.get("rol") != "estudiante":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=MENSAJE_403_ESTUDIANTE
        )
    return usuario


def get_docente(usuario: dict = Depends(get_usuario_actual)) -> dict:
    """Rutas del docente: 403 si el token es de un estudiante."""
    if usuario.get("rol") != "docente":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=MENSAJE_403_DOCENTE
        )
    return usuario


@router.post(
    "/estudiante/registro", response_model=AuthOut, status_code=status.HTTP_201_CREATED
)
def registro_estudiante(payload: EstudianteRegistro) -> AuthOut:
    return auth_service.registrar_estudiante(payload)


@router.post("/estudiante/login", response_model=AuthOut)
def login_estudiante(payload: EstudianteLogin) -> AuthOut:
    return auth_service.iniciar_sesion_estudiante(payload)


@router.post(
    "/docente/registro", response_model=AuthOut, status_code=status.HTTP_201_CREATED
)
def registro_docente(payload: DocenteRegistro) -> AuthOut:
    return auth_service.registrar_docente(payload)


@router.post("/docente/login", response_model=AuthOut)
def login_docente(payload: DocenteLogin) -> AuthOut:
    return auth_service.iniciar_sesion_docente(payload)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(usuario: dict = Depends(get_usuario_actual)) -> None:
    auth_service.cerrar_sesion(usuario["token"])
