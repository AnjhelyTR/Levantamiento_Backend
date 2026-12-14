"""Endpoints de `juego` (HUE10/11): lista con costo en copas y partida cobrada."""

from fastapi import APIRouter, Depends, HTTPException, status

from apis.auth import get_estudiante
from schemas.juego import JuegoOut, PartidaOut
from services import juego_service

router = APIRouter(prefix="/api/juego", tags=["juego"])


@router.get("", response_model=list[JuegoOut])
def listar(usuario: dict = Depends(get_estudiante)) -> list[JuegoOut]:
    """Juegos activos con su costo y si el saldo alcanza (HUE11)."""
    return juego_service.listar(usuario["id_estudiante"])


@router.post(
    "/{id_juego}/partida", response_model=PartidaOut, status_code=status.HTTP_201_CREATED
)
def jugar(id_juego: int, usuario: dict = Depends(get_estudiante)) -> PartidaOut:
    """Cobra una partida; 409 "Te faltan X copas..." si el saldo no alcanza (HUE10)."""
    partida = juego_service.jugar(usuario["id_estudiante"], id_juego)
    if partida is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Juego no encontrado"
        )
    return partida
