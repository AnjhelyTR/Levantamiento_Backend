"""Endpoints de `libro`: catalogo, detalle, contenido, descarga y cuestionario."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from apis.auth import get_docente, get_estudiante
from schemas.cuestionario import CuestionarioOut
from schemas.estudiante_libro import EstudianteLibroOut
from schemas.libro import CatalogoOut, LibroContenidoOut, LibroCreadoOut, LibroOut
from services import cuestionario_service, estudiante_libro_service, libro_service

router = APIRouter(prefix="/api/libro", tags=["libro"])

_NO_ENCONTRADO = "Libro no encontrado"


@router.get("", response_model=CatalogoOut)
def listar(
    usuario: dict = Depends(get_estudiante),
    id_categoria: int | None = Query(default=None, ge=1),
    edad: int | None = Query(default=None, ge=0, le=18),
    buscar: str | None = Query(default=None, max_length=200),
    solo_no_descargados: bool = Query(default=False),
) -> CatalogoOut:
    """Libros activos por categoria y edad recomendada (HUE02).

    Con `solo_no_descargados=true` oculta los que ya tiene descargados (HUE17).
    """
    return libro_service.listar(
        usuario["id_estudiante"],
        id_categoria=id_categoria,
        edad=edad,
        buscar=buscar,
        solo_no_descargados=solo_no_descargados,
    )


@router.post("", response_model=LibroCreadoOut, status_code=status.HTTP_201_CREATED)
def crear(
    _: dict = Depends(get_docente),
    titulo: str = Form(min_length=1, max_length=150),
    descripcion: str | None = Form(default=None, max_length=2000),
    id_grado: int = Form(ge=1),
    id_tipo_texto: int = Form(ge=1),
    id_categoria: int = Form(ge=1),
    autor_nombres: str = Form(min_length=1, max_length=100),
    autor_apellidos: str | None = Form(default=None, max_length=100),
    fecha_publicacion: date | None = Form(default=None),
    texto: str | None = Form(default=None),
    archivo: UploadFile | None = File(default=None),
) -> LibroCreadoOut:
    """El docente registra un libro con un PDF o con texto largo (multipart)."""
    pdf = None
    if archivo is not None and archivo.filename:
        # Se lee un byte de mas para detectar archivos sobre el limite.
        pdf = archivo.file.read(libro_service.MAX_BYTES_PDF + 1)
    return libro_service.crear(
        {
            "titulo": titulo,
            "descripcion": descripcion,
            "id_grado": id_grado,
            "id_tipo_texto": id_tipo_texto,
            "id_categoria": id_categoria,
            "autor_nombres": autor_nombres,
            "autor_apellidos": autor_apellidos,
            "fecha_publicacion": fecha_publicacion,
        },
        pdf=pdf,
        texto=texto,
    )


@router.get("/docente", response_model=list[LibroOut])
def listar_para_docente(
    _: dict = Depends(get_docente),
    id_categoria: int = Query(ge=1),
) -> list[LibroOut]:
    """Libros activos de una categoria, de cualquier docente, por titulo (solo lectura).

    Se declara antes de `/{id_libro}` para que "docente" no se tome como un id.
    """
    return libro_service.listar_por_categoria(id_categoria)


@router.get("/{id_libro}", response_model=LibroOut)
def obtener(id_libro: int, usuario: dict = Depends(get_estudiante)) -> LibroOut:
    """Titulo, descripcion, autor y categoria (HUE03)."""
    libro = libro_service.obtener(usuario["id_estudiante"], id_libro)
    if libro is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return libro


@router.get("/{id_libro}/contenido", response_model=LibroContenidoOut)
def contenido(id_libro: int, usuario: dict = Depends(get_estudiante)) -> LibroContenidoOut:
    """Paginas del libro para guardarlo y leerlo sin conexion (HUE04)."""
    datos = estudiante_libro_service.contenido(usuario["id_estudiante"], id_libro)
    if datos is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return datos


@router.get(
    "/{id_libro}/pagina/{numero}",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
)
def pagina_pdf(
    id_libro: int, numero: int, usuario: dict = Depends(get_estudiante)
) -> Response:
    """Pagina de un libro PDF como imagen PNG, para leerlo sin guardarlo."""
    png = estudiante_libro_service.pagina_pdf(usuario["id_estudiante"], id_libro, numero)
    if png is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Página no encontrada")
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.post(
    "/{id_libro}/descargar",
    response_model=EstudianteLibroOut,
    status_code=status.HTTP_201_CREATED,
)
def descargar(id_libro: int, usuario: dict = Depends(get_estudiante)) -> EstudianteLibroOut:
    """Descarga el libro; 409 si ya esta descargado o hay 10 (HUE16/17/19)."""
    fila = estudiante_libro_service.descargar(usuario["id_estudiante"], id_libro)
    if fila is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return fila


@router.get("/{id_libro}/cuestionario", response_model=CuestionarioOut)
def cuestionario(id_libro: int, usuario: dict = Depends(get_estudiante)) -> CuestionarioOut:
    """Cuestionario del libro sin las respuestas; 409 si no lo termino (HUE06)."""
    datos = cuestionario_service.obtener_de_libro(usuario["id_estudiante"], id_libro)
    if datos is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NO_ENCONTRADO)
    return datos
