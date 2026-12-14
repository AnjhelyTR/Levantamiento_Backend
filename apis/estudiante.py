"""Endpoints de `estudiante`: gestion por el docente y perfil propio (HUE09/12/13)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from apis.auth import get_docente, get_estudiante
from schemas.copa import CopaSaldoOut
from schemas.estadistica import EstadisticaOut
from schemas.estudiante import (
    EstudianteCreate,
    EstudianteOut,
    EstudianteUpdate,
    EstudianteVincular,
    ImportarIn,
    ImportarOut,
    PerfilOut,
)
from schemas.historial import HistorialOut
from services import estadistica_service, estudiante_service

router = APIRouter(prefix="/api/estudiante", tags=["estudiante"])

_NO_ENCONTRADO = "Estudiante no encontrado"


# --- Rutas del propio estudiante (van antes de /{id_estudiante}) ------------


@router.get("/perfil", response_model=PerfilOut)
def perfil(usuario: dict = Depends(get_estudiante)) -> PerfilOut:
    """Datos, copas y contador de cupo tipo "7 de 10" (HUE13)."""
    datos = estudiante_service.perfil(usuario["id_estudiante"])
    if datos is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return datos


@router.get("/copa", response_model=CopaSaldoOut)
def copa(usuario: dict = Depends(get_estudiante)) -> CopaSaldoOut:
    """Copas acumuladas, ganadas y gastadas (HUE09)."""
    return estadistica_service.saldo_copas(usuario["id_estudiante"])


@router.get("/estadistica", response_model=EstadisticaOut)
def estadistica(usuario: dict = Depends(get_estudiante)) -> EstadisticaOut:
    """Libros terminados y paginas leidas (HUE12)."""
    return estadistica_service.obtener(usuario["id_estudiante"])


@router.get("/historial", response_model=HistorialOut)
def historial(usuario: dict = Depends(get_estudiante)) -> HistorialOut:
    """Avance conservado aunque se eliminen libros (HUE07/18)."""
    return estadistica_service.historial(usuario["id_estudiante"])


# --- Gestion por el docente -------------------------------------------------


@router.get("", response_model=list[EstudianteOut])
def listar(
    docente: dict = Depends(get_docente),
    estado: str | None = Query(default=None, description="AC (activo) o IN (inactivo)"),
) -> list[EstudianteOut]:
    """Solo los estudiantes vinculados al docente logueado."""
    return estudiante_service.listar(docente["id_docente"], estado)


@router.post("/importar", response_model=ImportarOut)
def importar(payload: ImportarIn, docente: dict = Depends(get_docente)) -> ImportarOut:
    """Importacion masiva (HUD04): upsert por DNI; devuelve creados, actualizados y rechazados."""
    return estudiante_service.importar(payload.filas, docente["id_docente"])


@router.post("/vincular", response_model=EstudianteOut)
def vincular(
    payload: EstudianteVincular, docente: dict = Depends(get_docente)
) -> EstudianteOut:
    """Agrega a la lista un estudiante ya registrado buscandolo por DNI."""
    estudiante = estudiante_service.vincular(payload.dni, docente["id_docente"])
    if estudiante is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay ningún estudiante con ese DNI",
        )
    return estudiante


@router.get("/{id_estudiante}", response_model=EstudianteOut)
def obtener(id_estudiante: int, docente: dict = Depends(get_docente)) -> EstudianteOut:
    """404 si no existe o no es de este docente (no se revela cual de los dos)."""
    estudiante = estudiante_service.obtener(id_estudiante, docente["id_docente"])
    if estudiante is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return estudiante


@router.post("", response_model=EstudianteOut, status_code=status.HTTP_201_CREATED)
def crear(payload: EstudianteCreate, docente: dict = Depends(get_docente)) -> EstudianteOut:
    return estudiante_service.crear(payload, docente["id_docente"])


@router.put("/{id_estudiante}", response_model=EstudianteOut)
def actualizar(
    id_estudiante: int, payload: EstudianteUpdate, docente: dict = Depends(get_docente)
) -> EstudianteOut:
    """404 si no existe o no es de este docente."""
    estudiante = estudiante_service.actualizar(id_estudiante, payload, docente["id_docente"])
    if estudiante is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return estudiante


@router.delete("/{id_estudiante}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(id_estudiante: int, docente: dict = Depends(get_docente)) -> None:
    """Borrado logico (estado='IN'). 404 si no existe o no es de este docente."""
    if not estudiante_service.eliminar(id_estudiante, docente["id_docente"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
