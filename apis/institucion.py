"""Endpoints de `institucion_educativa`: listado para elegir la institucion."""

from fastapi import APIRouter, HTTPException, Query, status

from schemas.institucion import InstitucionOut
from services import institucion_service

router = APIRouter(prefix="/api/institucion", tags=["institucion"])


# Publico a proposito: el registro de docente (HUD01) lo necesita antes de que
# exista una sesion.
@router.get("", response_model=list[InstitucionOut])
def listar(
    estado: str | None = Query(default=None, description="AC (activa) o IN (inactiva)"),
) -> list[InstitucionOut]:
    return institucion_service.listar(estado)


@router.get("/{id_institucion}", response_model=InstitucionOut)
def obtener(id_institucion: int) -> InstitucionOut:
    institucion = institucion_service.obtener(id_institucion)
    if institucion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institucion educativa no encontrada",
        )
    return institucion
