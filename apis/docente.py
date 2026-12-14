"""Endpoints de `docente`: gestion de cuentas de docentes (solo docentes)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from apis.auth import get_docente
from schemas.docente import DocenteCreate, DocenteOut, DocenteUpdate
from services import docente_service

router = APIRouter(prefix="/api/docente", tags=["docente"])

_NO_ENCONTRADO = "Docente no encontrado"


def _solo_la_propia(id_docente: int, actual: dict) -> None:
    """Mismo 404 que un id inexistente, para no revelar que esa cuenta existe."""
    if id_docente != actual["id_docente"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)


@router.get("", response_model=list[DocenteOut])
def listar(
    actual: dict = Depends(get_docente),
    estado: str | None = Query(default=None, description="AC (activo) o IN (inactivo)"),
) -> list[DocenteOut]:
    """Solo la cuenta del docente logueado: nadie ve a los demas docentes."""
    return [
        d for d in docente_service.listar(estado) if d["id_docente"] == actual["id_docente"]
    ]


@router.get("/{id_docente}", response_model=DocenteOut)
def obtener(id_docente: int, actual: dict = Depends(get_docente)) -> DocenteOut:
    """404 si no existe o no es tu cuenta (no se revela cual de los dos)."""
    _solo_la_propia(id_docente, actual)
    docente = docente_service.obtener(id_docente)
    if docente is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return docente


@router.post("", response_model=DocenteOut, status_code=status.HTTP_201_CREATED)
def crear(payload: DocenteCreate, _: dict = Depends(get_docente)) -> DocenteOut:
    return docente_service.crear(payload)


@router.put("/{id_docente}", response_model=DocenteOut)
def actualizar(
    id_docente: int, payload: DocenteUpdate, actual: dict = Depends(get_docente)
) -> DocenteOut:
    """Edita solo tu cuenta (incluido el estado). 404 si no es la tuya."""
    _solo_la_propia(id_docente, actual)
    docente = docente_service.actualizar(id_docente, payload)
    if docente is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return docente


@router.delete("/{id_docente}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(id_docente: int, actual: dict = Depends(get_docente)) -> None:
    """Elimina solo tu cuenta. 404 si no es la tuya; 409 si tienes estudiantes asignados."""
    _solo_la_propia(id_docente, actual)
    if not docente_service.eliminar(id_docente):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
