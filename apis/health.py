"""Endpoints de salud del servicio (API y base de datos)."""

from fastapi import APIRouter

from services import sistema_service

router = APIRouter(prefix="/api", tags=["salud"])


@router.get("/health")
def health() -> dict:
    """Estado del API y de la conexion con MySQL."""
    return sistema_service.estado()