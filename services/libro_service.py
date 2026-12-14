"""Reglas de negocio del catalogo de `libro` (HUE02/03).

Se listan los libros activos por `categoria` y por `edad_recomendada`: el
estudiante ve los libros recomendados hasta su edad.
"""

from __future__ import annotations

import re

from repositories import (
    archivo_libro_repository,
    autor_repository,
    categoria_repository,
    database,
    estudiante_libro_repository,
    estudiante_repository,
    grado_repository,
    libro_repository,
)
from services import estudiante_service
from services.estudiante_libro_service import LIMITE_DESCARGAS


def a_salida(fila: dict) -> dict:
    """Fila del repositorio -> forma de LibroOut (banderas como bool)."""
    return {
        "id_libro": fila["id_libro"],
        "titulo": fila["titulo"],
        "descripcion": fila.get("descripcion"),
        "edad_recomendada": fila["edad_recomendada"],
        "estado": fila["estado"],
        "id_categoria": fila["id_categoria"],
        "categoria": fila["categoria"],
        "autor": fila.get("autor"),
        "fecha_publicacion": fila.get("fecha_publicacion"),
        "total_paginas": fila["total_paginas"],
        "descargado": fila.get("estado_descarga") == "SI",
        "terminado": fila.get("terminado") == "SI",
        "paginas_leidas": int(fila.get("paginas_leidas") or 0),
        "pagina_actual": int(fila.get("pagina_actual") or 1),
    }


def listar(
    id_estudiante: int,
    id_categoria: int | None = None,
    edad: int | None = None,
    buscar: str | None = None,
    solo_no_descargados: bool = False,
) -> dict:
    """Catalogo + contador de cupo; sin `edad` se usa la del estudiante.

    `solo_no_descargados` oculta los libros ya descargados (HUE17); el
    contador de cupo no depende de ese filtro.
    """
    if edad is None:
        estudiante = estudiante_repository.obtener_por_id(id_estudiante)
        if estudiante is not None:
            edad = estudiante_service.calcular_edad(estudiante.get("fecha_nacimiento"))

    buscar = buscar.strip() if buscar else None
    filas = libro_repository.listar(
        id_estudiante,
        id_categoria=id_categoria,
        edad=edad,
        buscar=buscar or None,
        solo_no_descargados=solo_no_descargados,
    )
    return {
        "libros": [a_salida(f) for f in filas],
        "descargas_activas": estudiante_libro_repository.contar_descargas_activas(
            id_estudiante
        ),
        "limite_descargas": LIMITE_DESCARGAS,
    }


def listar_por_categoria(id_categoria: int) -> list[dict]:
    """Libros activos de la categoria para el docente (solo lectura)."""
    return [a_salida(f) for f in libro_repository.listar_por_categoria(id_categoria)]


def obtener(id_estudiante: int, id_libro: int) -> dict | None:
    """Detalle del libro (HUE03) o None si no existe o esta inactivo."""
    fila = libro_repository.obtener(id_estudiante, id_libro)
    return a_salida(fila) if fila else None


# --- Registro de libros por el docente ---------------------------------------

# 1.º grado de primaria ~ 6 anos: edad_recomendada = EDAD_BASE_PRIMARIA + grado.
EDAD_BASE_PRIMARIA = 5
# Secundaria empieza despues de los 6 grados de primaria.
GRADOS_PRIMARIA = 6
# Caracteres aproximados por pagina al dividir un texto largo.
CARACTERES_POR_PAGINA = 900
MIN_CARACTERES_TEXTO = 50
MAX_CARACTERES_TEXTO = 1_000_000
MAX_BYTES_PDF = 25 * 1024 * 1024

FORMATO_TEXTO = "texto"
FORMATO_PDF = "pdf"


def edad_por_grado(grado: dict) -> int:
    """Edad recomendada a partir del grado ("3.º grado" de Primaria -> 8)."""
    coincidencia = re.search(r"\d+", str(grado.get("nombres") or ""))
    if coincidencia is None:
        raise ValueError("No se pudo calcular la edad recomendada de ese grado")
    numero = int(coincidencia.group())
    if "secund" in str(grado.get("nivel") or "").lower():
        numero += GRADOS_PRIMARIA
    return EDAD_BASE_PRIMARIA + numero


def _cortar(parrafo: str, limite: int):
    """Trozos de un parrafo que caben en una pagina: frases y, si no, palabras."""
    if len(parrafo) <= limite:
        yield parrafo
        return
    for frase in re.split(r"(?<=[.!?…])\s+", parrafo):
        if len(frase) <= limite:
            yield frase
            continue
        actual = ""
        for palabra in frase.split(" "):
            # Una "palabra" mas larga que la pagina se corta a la fuerza.
            while len(palabra) > limite:
                if actual:
                    yield actual
                    actual = ""
                yield palabra[:limite]
                palabra = palabra[limite:]
            candidato = f"{actual} {palabra}" if actual else palabra
            if len(candidato) <= limite:
                actual = candidato
            else:
                yield actual
                actual = palabra
        if actual:
            yield actual


def dividir_en_paginas(texto: str, limite: int = CARACTERES_POR_PAGINA) -> list[str]:
    """Divide un texto largo en paginas de hasta `limite` caracteres.

    Respeta los parrafos (separados por una linea en blanco) mientras quepan;
    un parrafo mas largo se corta por frases y, en ultimo caso, por palabras.
    """
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    paginas: list[str] = []
    actual = ""
    for parrafo in re.split(r"\n\s*\n", texto):
        parrafo = " ".join(parrafo.split())
        if not parrafo:
            continue
        for numero, trozo in enumerate(_cortar(parrafo, limite)):
            union = "\n\n" if numero == 0 else " "
            candidato = f"{actual}{union}{trozo}" if actual else trozo
            if len(candidato) <= limite:
                actual = candidato
            else:
                paginas.append(actual)
                actual = trozo
    if actual:
        paginas.append(actual)
    return paginas


def contar_paginas_pdf(contenido: bytes) -> int:
    """Numero de paginas del PDF; ValueError si no es un PDF valido."""
    if not contenido.startswith(b"%PDF-"):
        raise ValueError("El archivo debe ser un PDF")
    total = archivo_libro_repository.contar_paginas_pdf(contenido)
    if total < 1:
        raise ValueError("El PDF no tiene páginas")
    return total


def crear(datos: dict, pdf: bytes | None = None, texto: str | None = None) -> dict:
    """Registra un libro del docente (libro + autor_libro) con PDF o texto.

    `datos`: titulo, descripcion, id_grado, id_tipo_texto, id_categoria,
    autor_nombres, autor_apellidos, fecha_publicacion. El grado se guarda como
    `edad_recomendada` porque `libro` no tiene columna de grado.
    """
    titulo = (datos.get("titulo") or "").strip()
    if not titulo:
        raise ValueError("El título es obligatorio")
    autor_nombres = (datos.get("autor_nombres") or "").strip()
    if not autor_nombres:
        raise ValueError("El nombre del autor es obligatorio")
    autor_apellidos = (datos.get("autor_apellidos") or "").strip() or None
    descripcion = (datos.get("descripcion") or "").strip() or None

    grado = grado_repository.obtener_activo(datos["id_grado"])
    if grado is None:
        raise ValueError("El grado indicado no existe")
    categoria = categoria_repository.obtener_activa(datos["id_categoria"])
    if categoria is None:
        raise ValueError("La categoría indicada no existe")
    if int(categoria["id_tipo_texto"]) != int(datos["id_tipo_texto"]):
        raise ValueError("La categoría no pertenece a ese tipo de texto")

    texto = (texto or "").strip() or None
    if (pdf is None) == (texto is None):
        raise ValueError("Sube un PDF o pega el texto del libro (solo uno de los dos)")

    if pdf is not None:
        if len(pdf) > MAX_BYTES_PDF:
            raise ValueError("El PDF no puede pasar de 25 MB")
        total_paginas = contar_paginas_pdf(pdf)
        archivo_url = archivo_libro_repository.guardar_pdf(pdf)
        formato = FORMATO_PDF
    else:
        if len(texto) < MIN_CARACTERES_TEXTO:
            raise ValueError(f"El texto debe tener al menos {MIN_CARACTERES_TEXTO} caracteres")
        if len(texto) > MAX_CARACTERES_TEXTO:
            raise ValueError("El texto es demasiado largo")
        paginas = dividir_en_paginas(texto)
        total_paginas = len(paginas)
        archivo_url = archivo_libro_repository.guardar_texto(
            {"titulo": titulo, "paginas": paginas}
        )
        formato = FORMATO_TEXTO

    edad = edad_por_grado(grado)
    try:
        with database.transaccion() as conexion:
            id_libro = libro_repository.crear(
                {
                    "titulo": titulo,
                    "descripcion": descripcion,
                    "edad_recomendada": edad,
                    "id_categoria": categoria["id_categoria"],
                    "fecha_publicacion": datos.get("fecha_publicacion"),
                    "total_paginas": total_paginas,
                    "archivo_url": archivo_url,
                },
                conexion,
            )
            autor = autor_repository.buscar_activo(autor_nombres, autor_apellidos, conexion)
            id_autor = (
                autor["id_autor"]
                if autor
                else autor_repository.crear(autor_nombres, autor_apellidos, conexion)
            )
            autor_repository.vincular_libro(id_autor, id_libro, conexion)
    except Exception:
        # Sin fila en `libro` el archivo quedaria huerfano.
        archivo_libro_repository.borrar(archivo_url)
        raise

    return {
        "id_libro": id_libro,
        "titulo": titulo,
        "edad_recomendada": edad,
        "id_categoria": categoria["id_categoria"],
        "categoria": categoria["nombre"],
        "tipo_texto": categoria["tipo_texto"],
        "autor": " ".join(p for p in (autor_nombres, autor_apellidos) if p),
        "total_paginas": total_paginas,
        "formato": formato,
    }
