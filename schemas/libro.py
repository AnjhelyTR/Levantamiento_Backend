"""Esquemas de `libro` (HUE02/03/04)."""

from datetime import date

from pydantic import BaseModel


class LibroOut(BaseModel):
    id_libro: int
    titulo: str
    descripcion: str | None = None
    edad_recomendada: int
    estado: str
    id_categoria: int
    categoria: str
    autor: str | None = None  # autores via autor_libro, separados por coma
    fecha_publicacion: date | None = None
    total_paginas: int
    # Estado del libro para el estudiante (estudiante_libro)
    descargado: bool
    terminado: bool
    paginas_leidas: int
    pagina_actual: int


class CatalogoOut(BaseModel):
    """Catalogo + indicador de cupo (HUE02/13)."""

    libros: list[LibroOut]
    descargas_activas: int
    limite_descargas: int


class PaginaOut(BaseModel):
    numero_pagina: int
    contenido: str


class LibroContenidoOut(BaseModel):
    """Libro completo para guardar en el dispositivo y leer sin conexion (HUE04)."""

    id_libro: int
    titulo: str
    autor: str | None = None
    categoria: str
    total_paginas: int
    # "texto": paginas en `paginas`; "pdf": se lee por /api/libro/{id}/pdf.
    formato: str = "texto"
    paginas: list[PaginaOut]


class LibroCreadoOut(BaseModel):
    """Libro registrado por el docente con PDF o texto largo."""

    id_libro: int
    titulo: str
    edad_recomendada: int
    id_categoria: int
    categoria: str
    tipo_texto: str
    autor: str
    total_paginas: int
    formato: str
