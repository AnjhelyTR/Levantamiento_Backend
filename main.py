"""Booki - API Backend (FastAPI + MySQL 8.0 en Docker).

Estructura obligatoria del proyecto:

    main.py          -> este archivo: entrada de la aplicacion
    apis/            -> rutas HTTP (solo entrada/salida, sin logica)
    services/        -> reglas de negocio
    repositories/    -> acceso a datos en SQL PURO (PROHIBIDO usar ORM)
    schemas/         -> modelos Pydantic de request/response

La configuracion de la base de datos se lee desde backend/.env. Las tablas
ya existen en la base `booki`: la API no crea ni altera tablas. Con
DB_SEED=true el lifespan siembra el catalogo si esta vacio; si MySQL esta
caido, la API arranca igual y responde 503.

Levantar SIEMPRE sin --reload:
    uv run python -m uvicorn main:app --host 0.0.0.0 --port 8000
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymysql import err as pymysql_err

from apis.auth import router as auth_router
from apis.cuestionario import router as cuestionario_router
from apis.docente import router as docente_router
from apis.estudiante import router as estudiante_router
from apis.estudiante_libro import router as estudiante_libro_router
from apis.health import router as health_router
from apis.institucion import router as institucion_router
from apis.juego import router as juego_router
from apis.libro import router as libro_router
from apis.material import router as material_router
from apis.seguimiento import router as seguimiento_router
from repositories import database, semillas
from services.excepciones import ConflictoDeNegocio, NoAutenticado

# Carga backend/.env (raiz de este backend) antes de leer cualquier variable.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)


def _flag(nombre: str, por_defecto: str = "false") -> bool:
    """Interpreta una variable de entorno booleana (DB_SEED)."""
    valor = os.getenv(nombre, por_defecto).strip().lower()
    return valor in {"1", "true", "yes", "si", "sí"}


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Siembra el catalogo al arrancar solo si DB_SEED=true."""
    try:
        if _flag("DB_SEED"):
            semillas.sembrar()
    except Exception as exc:  # noqa: BLE001 - la API debe arrancar aunque la BD este caida
        print(f"[Booki] Base de datos no disponible: {exc}")
    yield


app = FastAPI(
    title="Booki API",
    version="0.3.0",
    description=(
        "API del proyecto Booki sobre el esquema de 16 tablas en singular: "
        "catálogo por categoría y edad, máximo 10 libros descargados, 1 copa "
        "por página nueva con al menos 2 minutos, 5 copas por cuestionario y "
        "juegos con costo por partida. Sin ORM: todo el SQL vive en repositories/."
    ),
    lifespan=lifespan,
)

# --- CORS (necesario para Flutter Web) ---
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
_origins = ["*"] if not _origins or "*" in _origins else _origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials="*" not in _origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["salud"])
def raiz() -> dict:
    return {
        "app": "Booki",
        "documentacion": "/docs",
        "health": "/api/health",
        "version": app.version,
    }


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(material_router)
app.include_router(institucion_router)
app.include_router(docente_router)
app.include_router(estudiante_router)
app.include_router(libro_router)
app.include_router(estudiante_libro_router)
app.include_router(cuestionario_router)
app.include_router(juego_router)
app.include_router(seguimiento_router)


# --- Manejadores de error -------------------------------------------------
# services/ y repositories/ lanzan excepciones simples (ValueError,
# ConflictoDeNegocio, NoAutenticado e IntegrityError) y aqui se traducen a
# codigos HTTP.


@app.exception_handler(ValueError)
async def _regla_de_negocio(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(ConflictoDeNegocio)
async def _conflicto(_: Request, exc: ConflictoDeNegocio) -> JSONResponse:
    """Cupo o saldo en conflicto con el estado actual (HUE05/10/16/19)."""
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(NoAutenticado)
async def _no_autenticado(_: Request, exc: NoAutenticado) -> JSONResponse:
    """Credenciales invalidas o cuenta desactivada (HUE01/HUD01)."""
    return JSONResponse(status_code=401, content={"detail": str(exc)})


@app.exception_handler(pymysql_err.IntegrityError)
async def _integridad(_: Request, exc: pymysql_err.IntegrityError) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"detail": f"Operacion no permitida: {exc.args}"},
    )


@app.exception_handler(pymysql_err.Error)
async def _base_de_datos(_: Request, exc: pymysql_err.Error) -> JSONResponse:
    """Sin servidor MySQL o sin conexion: 503 en vez de 500."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "Base de datos no disponible: revise las variables DB_* en "
                "backend/.env y que MySQL este en marcha "
                f"({type(exc).__name__})."
            )
        },
    )


@app.exception_handler(RequestValidationError)
async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
    errores = []
    for error in exc.errors():
        campo = ".".join(str(p) for p in error["loc"] if p != "body")
        errores.append(f"{campo}: {error['msg']}" if campo else error["msg"])
    return JSONResponse(
        status_code=422,
        content={"detail": f"Datos invalidos -> {'; '.join(errores)}"},
    )
