"""Pruebas del registro de libros por el docente (PDF o texto largo)."""

import pytest

from services import libro_service as servicio
from tests.conftest import ConexionFalsa

_DATOS = {
    "titulo": "Un libro largo",
    "descripcion": "",
    "id_grado": 3,
    "id_tipo_texto": 1,
    "id_categoria": 2,
    "autor_nombres": "Ciro",
    "autor_apellidos": "Alegria",
    "fecha_publicacion": None,
}


def _preparar(monkeypatch, autor_existente=None, fallar_insert=False):
    conexion = ConexionFalsa()
    monkeypatch.setattr(servicio.database, "get_connection", lambda: conexion)
    monkeypatch.setattr(
        servicio.grado_repository,
        "obtener_activo",
        lambda id_grado: {"id_grado": id_grado, "nombres": "3.º grado", "nivel": "Primaria"},
    )
    monkeypatch.setattr(
        servicio.categoria_repository,
        "obtener_activa",
        lambda id_cat: {
            "id_categoria": id_cat,
            "nombre": "Cuentos",
            "id_tipo_texto": 1,
            "tipo_texto": "Narrativo",
        },
    )
    estado = {"guardados": [], "borrados": [], "libro": None, "autores": [], "vinculos": []}

    def _guardar_texto(datos):
        estado["guardados"].append(datos)
        return "subido/texto/x.json"

    monkeypatch.setattr(servicio.archivo_libro_repository, "guardar_texto", _guardar_texto)
    monkeypatch.setattr(
        servicio.archivo_libro_repository,
        "guardar_pdf",
        lambda contenido: estado["guardados"].append(contenido) or "subido/pdf/x.pdf",
    )
    monkeypatch.setattr(
        servicio.archivo_libro_repository, "borrar", lambda url: estado["borrados"].append(url)
    )

    def _crear_libro(datos, conexion=None):
        if fallar_insert:
            raise RuntimeError("fallo la BD")
        estado["libro"] = datos
        return 40

    monkeypatch.setattr(servicio.libro_repository, "crear", _crear_libro)
    monkeypatch.setattr(
        servicio.autor_repository, "buscar_activo", lambda n, a, conexion=None: autor_existente
    )
    monkeypatch.setattr(
        servicio.autor_repository,
        "crear",
        lambda n, a, conexion=None: estado["autores"].append((n, a)) or 11,
    )
    monkeypatch.setattr(
        servicio.autor_repository,
        "vincular_libro",
        lambda id_autor, id_libro, conexion=None: estado["vinculos"].append((id_autor, id_libro)),
    )
    estado["conexion"] = conexion
    return estado


def test_edad_por_grado():
    assert servicio.edad_por_grado({"nombres": "1.º grado", "nivel": "Primaria"}) == 6
    assert servicio.edad_por_grado({"nombres": "6.º grado", "nivel": "Primaria"}) == 11
    assert servicio.edad_por_grado({"nombres": "1.º año", "nivel": "Secundaria"}) == 12


def test_dividir_respeta_el_limite_y_no_pierde_texto():
    parrafo = "Había una vez un niño que leía mucho. " * 60
    texto = f"{parrafo}\n\nSegundo párrafo corto.\n\n{'palabra ' * 300}"
    paginas = servicio.dividir_en_paginas(texto, limite=200)
    assert len(paginas) > 5
    assert all(0 < len(p) <= 200 for p in paginas)
    assert " ".join(" ".join(paginas).split()) == " ".join(texto.split())


def test_dividir_texto_corto_es_una_pagina():
    assert servicio.dividir_en_paginas("Hola.\n\nAdiós.") == ["Hola.\n\nAdiós."]


def test_dividir_corta_palabras_gigantes():
    paginas = servicio.dividir_en_paginas("x" * 450, limite=200)
    assert [len(p) for p in paginas] == [200, 200, 50]


def test_crear_libro_de_texto_divide_en_paginas_y_crea_autor(monkeypatch):
    estado = _preparar(monkeypatch)
    texto = ("Una frase cualquiera del libro. " * 40 + "\n\n") * 5
    resultado = servicio.crear(_DATOS, texto=texto)

    assert resultado["formato"] == "texto"
    assert resultado["edad_recomendada"] == 8
    assert resultado["total_paginas"] == len(estado["guardados"][0]["paginas"]) > 1
    assert estado["libro"]["archivo_url"] == "subido/texto/x.json"
    assert estado["libro"]["total_paginas"] == resultado["total_paginas"]
    assert estado["autores"] == [("Ciro", "Alegria")]
    assert estado["vinculos"] == [(11, 40)]
    assert estado["conexion"].commiteada


def test_crear_reusa_el_autor_existente(monkeypatch):
    estado = _preparar(monkeypatch, autor_existente={"id_autor": 5})
    servicio.crear(_DATOS, texto="Texto suficientemente largo para ser un libro. " * 3)
    assert estado["autores"] == []
    assert estado["vinculos"] == [(5, 40)]


def test_crear_exige_pdf_o_texto_pero_no_ambos(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="solo uno"):
        servicio.crear(_DATOS)
    with pytest.raises(ValueError, match="solo uno"):
        servicio.crear(_DATOS, pdf=b"%PDF-1.4", texto="x" * 100)


def test_crear_rechaza_archivo_que_no_es_pdf(monkeypatch):
    estado = _preparar(monkeypatch)
    with pytest.raises(ValueError, match="PDF"):
        servicio.crear(_DATOS, pdf=b"hola, no soy un pdf")
    assert estado["guardados"] == []


def test_crear_rechaza_categoria_de_otro_tipo_de_texto(monkeypatch):
    _preparar(monkeypatch)
    with pytest.raises(ValueError, match="tipo de texto"):
        servicio.crear({**_DATOS, "id_tipo_texto": 2}, texto="x" * 100)


def test_si_falla_el_insert_se_borra_el_archivo(monkeypatch):
    estado = _preparar(monkeypatch, fallar_insert=True)
    with pytest.raises(RuntimeError):
        servicio.crear(_DATOS, texto="Texto suficientemente largo para ser un libro. " * 3)
    assert estado["borrados"] == ["subido/texto/x.json"]
    assert estado["conexion"].revocada


def test_crear_libro_pdf_cuenta_paginas(monkeypatch):
    estado = _preparar(monkeypatch)
    monkeypatch.setattr(servicio, "contar_paginas_pdf", lambda contenido: 12)
    resultado = servicio.crear(_DATOS, pdf=b"%PDF-1.7 ...")
    assert resultado["formato"] == "pdf"
    assert resultado["total_paginas"] == 12
    assert estado["libro"]["archivo_url"] == "subido/pdf/x.pdf"


def _pdf_de_prueba(paginas: int) -> bytes:
    import io

    import pypdfium2 as pdfium

    documento = pdfium.PdfDocument.new()
    for _ in range(paginas):
        documento.new_page(200, 300)
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()


def test_contar_paginas_de_un_pdf_real():
    assert servicio.contar_paginas_pdf(_pdf_de_prueba(3)) == 3
    with pytest.raises(ValueError, match="dañado"):
        servicio.contar_paginas_pdf(b"%PDF-1.4 basura")


def test_pagina_pdf_se_renderiza_como_png_y_se_cachea(monkeypatch, tmp_path):
    from repositories import archivo_libro_repository as archivos

    monkeypatch.setattr(archivos, "RAIZ_ARCHIVOS", tmp_path)
    url = archivos.guardar_pdf(_pdf_de_prueba(2))

    png = archivos.pagina_pdf_png(url, 2)
    assert png is not None and png[1:4] == b"PNG"
    assert archivos.pagina_pdf_png(url, 3) is None
    assert archivos.pagina_pdf_png(url, 0) is None
    assert list((tmp_path / archivos.CARPETA_CACHE).rglob("2.png"))
    assert archivos.pagina_pdf_png(url, 2) == png
    assert archivos.pagina_pdf_png("../fuera.pdf", 1) is None


# --- Lista de libros por categoria para el docente (solo lectura) ------------


def _fila(id_libro, titulo, autor="Ciro Alegria"):
    return {
        "id_libro": id_libro,
        "titulo": titulo,
        "descripcion": None,
        "edad_recomendada": 8,
        "estado": "AC",
        "id_categoria": 2,
        "categoria": "Cuentos",
        "fecha_publicacion": None,
        "total_paginas": 12,
        "archivo_url": "subido/texto/x.json",
        "autor": autor,
    }


def test_listar_por_categoria_devuelve_los_libros_en_forma_de_salida(monkeypatch):
    consultadas = []
    monkeypatch.setattr(
        servicio.libro_repository,
        "listar_por_categoria",
        lambda id_categoria: consultadas.append(id_categoria)
        or [_fila(1, "Ardilla"), _fila(2, "Zorro", autor=None)],
    )

    libros = servicio.listar_por_categoria(2)

    assert consultadas == [2]
    assert [l["titulo"] for l in libros] == ["Ardilla", "Zorro"]
    assert libros[0]["autor"] == "Ciro Alegria"
    assert libros[0]["total_paginas"] == 12
    assert libros[0]["edad_recomendada"] == 8
    assert libros[1]["autor"] is None
    assert libros[0]["descargado"] is False  # no hay estudiante: valores neutros


def test_listar_por_categoria_vacia_devuelve_lista_vacia(monkeypatch):
    monkeypatch.setattr(servicio.libro_repository, "listar_por_categoria", lambda i: [])
    assert servicio.listar_por_categoria(99) == []


def test_el_repositorio_lista_solo_activos_por_titulo_sin_datos_de_estudiante(monkeypatch):
    consultas = []
    monkeypatch.setattr(
        servicio.libro_repository.database,
        "consultar",
        lambda sql, parametros=(): consultas.append((sql, parametros)) or [],
    )

    servicio.libro_repository.listar_por_categoria(2)

    sql, parametros = consultas[0]
    assert parametros == (2,)
    assert "l.estado = 'AC'" in sql
    assert "ORDER BY l.titulo ASC" in sql
    assert "estudiante_libro" not in sql
    assert "edad_recomendada <=" not in sql


def test_un_estudiante_recibe_403_en_la_lista_para_docentes():
    # PENDIENTE: falta una prueba HTTP real (cliente de prueba de FastAPI contra
    # GET /api/libro/docente con token de estudiante). Requiere `httpx`, que aún
    # no es una dependencia del backend. Este test comprueba la dependencia
    # `get_docente`, el orden de las rutas y el 403, pero no hace una llamada HTTP.
    from fastapi import HTTPException

    from apis import libro as api
    from apis.auth import get_docente

    ruta = next(
        r for r in api.router.routes
        if r.path == "/api/libro/docente" and "GET" in r.methods
    )
    # La ruta exige get_docente (y se declara antes de /{id_libro}).
    assert get_docente in [d.call for d in ruta.dependant.dependencies]
    rutas = [r.path for r in api.router.routes]
    assert rutas.index("/api/libro/docente") < rutas.index("/api/libro/{id_libro}")

    with pytest.raises(HTTPException) as e:
        get_docente({"rol": "estudiante", "id_estudiante": 5})
    assert e.value.status_code == 403
