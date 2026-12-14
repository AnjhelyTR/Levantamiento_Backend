"""Endpoints de `cuestionario` (HUE06/08): responder y ganar 5 copas la primera vez."""

from fastapi import APIRouter, Depends, HTTPException, status

from apis.auth import get_estudiante
from schemas.cuestionario import CuestionarioResponder, CuestionarioResultado
from services import cuestionario_service

router = APIRouter(prefix="/api/cuestionario", tags=["cuestionario"])


@router.post("/{id_cuestionario}/responder", response_model=CuestionarioResultado)
def responder(
    id_cuestionario: int,
    payload: CuestionarioResponder,
    usuario: dict = Depends(get_estudiante),
) -> CuestionarioResultado:
    respuestas = [r.model_dump() for r in payload.respuestas]
    resultado = cuestionario_service.responder(
        usuario["id_estudiante"], id_cuestionario, respuestas
    )
    if resultado is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cuestionario no encontrado"
        )
    return resultado
