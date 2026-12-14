from fastapi import APIRouter, Depends, HTTPException, Response
from apis.auth import get_docente
from schemas.seguimiento import SeguimientoOut
from services import seguimiento_service

router = APIRouter(prefix="/api/seguimiento", tags=["seguimiento"])


@router.get("", response_model=SeguimientoOut)
def resumen(docente: dict = Depends(get_docente)):
    return seguimiento_service.resumen_docente(docente["id_docente"])


@router.put("/notificacion/{id_notificacion}/leida", status_code=204)
def leida(id_notificacion: int, docente: dict = Depends(get_docente)):
    if not seguimiento_service.marcar_leida(docente["id_docente"],id_notificacion):
        raise HTTPException(404,"Notificación no encontrada")
    return Response(status_code=204)
