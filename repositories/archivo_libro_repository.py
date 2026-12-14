"""Acceso a los archivos de contenido de un libro (`libro.archivo_url`).

`archivo_url` es una ruta relativa dentro de backend/archivos/. Hay dos tipos:

- `libro/<nombre>.json`: paginas de texto y, opcionalmente, la plantilla del
  cuestionario:

    {
      "paginas": ["texto de la pagina 1", "texto de la pagina 2", ...],
      "cuestionario": {
        "titulo": "...",
        "preguntas": [
          {"enunciado": "...",
           "opciones": [{"texto": "...", "es_correcta": true}, ...]}
        ]
      }
    }

- `subido/pdf/<nombre>.pdf`: PDF subido por el docente. Los libros de texto
  que registra el docente quedan en `subido/texto/<nombre>.json`.

Ninguno se sirve como archivo estatico publico: el JSON contiene las
respuestas correctas y los PDF solo los leen estudiantes con sesion. La API
entrega las paginas de texto y cada pagina del PDF (como PNG) por endpoints
con token.
"""

from __future__ import annotations

import io
import json
import uuid
from pathlib import Path

import pypdfium2 as pdfium

RAIZ_ARCHIVOS = Path(__file__).resolve().parents[1] / "archivos"
CARPETA_TEXTO = "subido/texto"
CARPETA_PDF = "subido/pdf"
# Paginas del PDF ya convertidas a PNG (se generan la primera vez que se leen).
CARPETA_CACHE = "subido/cache"
# Ancho en pixeles de cada pagina renderizada.
ANCHO_PAGINA_PX = 1000


def _ruta_segura(archivo_url: str | None) -> Path | None:
    """Ruta absoluta dentro de backend/archivos/ (sin '..' ni absolutas)."""
    if not archivo_url:
        return None
    ruta = (RAIZ_ARCHIVOS / archivo_url).resolve()
    if not ruta.is_relative_to(RAIZ_ARCHIVOS) or not ruta.is_file():
        return None
    return ruta


def es_pdf(archivo_url: str | None) -> bool:
    return bool(archivo_url) and archivo_url.lower().endswith(".pdf")


def leer(archivo_url: str | None) -> dict | None:
    """Devuelve el contenido JSON del libro o None si no hay archivo valido."""
    if es_pdf(archivo_url):
        return None
    ruta = _ruta_segura(archivo_url)
    if ruta is None:
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def ruta_pdf(archivo_url: str | None) -> Path | None:
    """Ruta del PDF del libro, o None si no es un PDF existente."""
    return _ruta_segura(archivo_url) if es_pdf(archivo_url) else None


def contar_paginas_pdf(contenido: bytes) -> int:
    """Paginas de un PDF en memoria; ValueError si no se puede abrir."""
    try:
        documento = pdfium.PdfDocument(contenido)
    except pdfium.PdfiumError as exc:
        raise ValueError("No se pudo leer el PDF: el archivo está dañado") from exc
    try:
        return len(documento)
    finally:
        documento.close()


def pagina_pdf_png(archivo_url: str, numero: int) -> bytes | None:
    """Pagina `numero` (desde 1) del PDF como PNG; None si no existe.

    La primera vez se renderiza con PDFium y se guarda en CARPETA_CACHE.
    """
    ruta = ruta_pdf(archivo_url)
    if ruta is None or numero < 1:
        return None
    cache = RAIZ_ARCHIVOS / CARPETA_CACHE / ruta.stem / f"{numero}.png"
    if cache.is_file():
        return cache.read_bytes()

    documento = pdfium.PdfDocument(str(ruta))
    try:
        if numero > len(documento):
            return None
        pagina = documento[numero - 1]
        escala = min(3.0, max(0.5, ANCHO_PAGINA_PX / max(1.0, pagina.get_width())))
        imagen = pagina.render(scale=escala).to_pil()
    finally:
        documento.close()

    salida = io.BytesIO()
    imagen.save(salida, format="PNG", optimize=True)
    png = salida.getvalue()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(png)
    return png


def _nuevo_nombre(carpeta: str, extension: str) -> tuple[str, Path]:
    relativa = f"{carpeta}/{uuid.uuid4().hex}{extension}"
    destino = RAIZ_ARCHIVOS / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)
    return relativa, destino


def guardar_texto(datos: dict) -> str:
    """Guarda las paginas como JSON y devuelve el `archivo_url` relativo."""
    relativa, destino = _nuevo_nombre(CARPETA_TEXTO, ".json")
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return relativa


def guardar_pdf(contenido: bytes) -> str:
    """Guarda el PDF y devuelve el `archivo_url` relativo."""
    relativa, destino = _nuevo_nombre(CARPETA_PDF, ".pdf")
    destino.write_bytes(contenido)
    return relativa


def borrar(archivo_url: str) -> None:
    """Quita un archivo recien guardado (si el INSERT del libro fallo)."""
    ruta = _ruta_segura(archivo_url)
    if ruta is not None:
        ruta.unlink(missing_ok=True)
