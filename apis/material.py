"""Endpoints de catalogos de apoyo: `grado`, `tipo_texto` y `categoria`."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from apis.auth import get_docente, get_usuario_actual
from schemas.categoria import CategoriaOut
from schemas.grado import GradoOut
from schemas.tipo_texto import TipoTextoOut
from services import material_service

router = APIRouter(prefix="/api", tags=["material"])


@router.get("/grado", response_model=list[GradoOut])
def grados() -> list[GradoOut]:
    """Publica: el formulario de registro del estudiante necesita los grados."""
    return material_service.listar_grados()


@router.get("/categoria", response_model=list[CategoriaOut])
def categorias(
    _: dict = Depends(get_usuario_actual),
    id_tipo_texto: int | None = Query(default=None, ge=1),
) -> list[CategoriaOut]:
    """Categorias activas para filtrar el catalogo (HUE02)."""
    return material_service.listar_categorias(id_tipo_texto)


@router.get("/tipo_texto", response_model=list[TipoTextoOut])
def tipos_texto(_: dict = Depends(get_docente)) -> list[TipoTextoOut]:
    """Tipos de texto para elegir materiales de ensenanza (HUD02)."""
    return material_service.listar_tipos_texto()


@router.get("/tipo_texto/{id_tipo_texto}/categoria", response_model=list[CategoriaOut])
def categorias_de_tipo_texto(
    id_tipo_texto: int, _: dict = Depends(get_docente)
) -> list[CategoriaOut]:
    """Categorias de un tipo de texto (HUD02)."""
    datos = material_service.categorias_de_tipo_texto(id_tipo_texto)
    if datos is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de texto no encontrado"
        )
    return datos
