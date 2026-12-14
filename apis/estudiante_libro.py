"""Endpoints de `estudiante_libro`: libros descargados y registro de lectura."""

from fastapi import APIRouter, Depends, HTTPException, status

from apis.auth import get_estudiante
from schemas.estudiante_libro import DescargasOut, LecturaCreate, LecturaOut
from services import estudiante_libro_service

router = APIRouter(prefix="/api/estudiante_libro", tags=["estudiante_libro"])


@router.get("", response_model=DescargasOut)
def listar(usuario: dict = Depends(get_estudiante)) -> DescargasOut:
    """Libros descargados + contador tipo "7 de 10" (HUE13)."""
    return estudiante_libro_service.listar_descargas(usuario["id_estudiante"])


@router.delete("/{id_libro}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(id_libro: int, usuario: dict = Depends(get_estudiante)) -> None:
    """Elimina el libro descargado conservando avance y copas (HUE15/18)."""
    if not estudiante_libro_service.eliminar(usuario["id_estudiante"], id_libro):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ese libro no está entre tus descargas",
        )


@router.post(
    "/{id_libro}/lectura", response_model=LecturaOut, status_code=status.HTTP_201_CREATED
)
def registrar_lectura(
    id_libro: int, payload: LecturaCreate, usuario: dict = Depends(get_estudiante)
) -> LecturaOut:
    """Tiempo en una pagina; 1 copa si es nueva y estuvo >= 120 s (HUE05)."""
    return estudiante_libro_service.registrar_lectura(
        usuario["id_estudiante"], id_libro, payload
    )
