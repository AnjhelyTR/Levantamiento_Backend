"""Reglas de negocio de `estudiante`: gestion por el docente y perfil (HUE13)."""

from __future__ import annotations

import re
from datetime import date

from repositories import (
    database,
    estudiante_libro_repository,
    estudiante_repository,
    grado_repository,
)
from schemas.estudiante import EstudianteCreate, EstudianteUpdate, FilaImportada
from services import auth_service, contrasena_service
from services.estudiante_libro_service import LIMITE_DESCARGAS
from services.excepciones import ConflictoDeNegocio

ESTADOS = ("AC", "IN")

# Los estudiantes importados no tienen clave hasta que se registran (HUD04).
CLAVE_PENDIENTE = ""
LARGO_MAX_NOMBRE = 100
_GRADO_IMPORTADO = re.compile(r"^(\d{1,2})\s*[°º]?$")


def calcular_edad(fecha_nacimiento: date | None, hoy: date | None = None) -> int | None:
    """Edad en anos cumplidos, o None si no hay fecha de nacimiento."""
    if fecha_nacimiento is None:
        return None
    hoy = hoy or date.today()
    cumplio = (hoy.month, hoy.day) >= (fecha_nacimiento.month, fecha_nacimiento.day)
    return hoy.year - fecha_nacimiento.year - (0 if cumplio else 1)


def _validar_fecha(fecha_nacimiento: date | None) -> None:
    if fecha_nacimiento is not None and fecha_nacimiento > date.today():
        raise ValueError("La fecha de nacimiento no puede ser futura")


def _validar_grado(id_grado: int) -> None:
    if not grado_repository.existe_activo(id_grado):
        raise ValueError("El grado indicado no existe")


def listar(id_docente: int, estado: str | None = None) -> list[dict]:
    """Solo los estudiantes vinculados al docente que consulta."""
    if estado is not None and estado not in ESTADOS:
        raise ValueError("El estado debe ser AC o IN")
    return estudiante_repository.listar(id_docente, estado)


def _si_es_del_docente(estudiante: dict | None, id_docente: int | None) -> dict | None:
    """El estudiante solo existe para el docente a cargo (`id_docente`).

    Para cualquier otro docente (o si el estudiante no tiene docente) devuelve
    None, igual que si no existiera: asi la API responde 404 y no revela que ese
    id esta en uso.
    """
    if estudiante is None or id_docente is None:
        return None
    if estudiante.get("id_docente") != id_docente:
        return None
    return estudiante


def obtener(id_estudiante: int, id_docente: int) -> dict | None:
    """Estudiante por id, solo si es del docente indicado."""
    return _si_es_del_docente(estudiante_repository.obtener_por_id(id_estudiante), id_docente)


def vincular(dni: str, id_docente: int) -> dict | None:
    """Agrega a la lista del docente un estudiante ya registrado (por DNI).

    None si no hay estudiante con ese DNI. Un estudiante que ya tiene otro
    docente no se le quita: el UPDATE solo afecta filas sin docente.
    """
    dni = (dni or "").strip()
    auth_service.validar_dni(dni)
    estudiante = estudiante_repository.obtener_por_dni(dni)
    if estudiante is None:
        return None
    if estudiante["estado"] != "AC":
        raise ValueError("Ese estudiante está inactivo")
    if estudiante.get("id_docente") == id_docente:
        raise ConflictoDeNegocio("Ese estudiante ya está en tu lista")
    if estudiante.get("id_docente") is not None:
        raise ConflictoDeNegocio("Ese estudiante ya está vinculado a otro docente")
    if not estudiante_repository.vincular_docente(dni, id_docente):
        raise ConflictoDeNegocio("Ese estudiante ya está vinculado a otro docente")
    return estudiante_repository.obtener_por_id(estudiante["id_estudiante"])


def crear(payload: EstudianteCreate, id_docente: int | None) -> dict:
    """Crea un estudiante a cargo del docente que lo registra."""
    auth_service.validar_dni(payload.dni)
    auth_service.validar_clave(payload.clave)
    _validar_fecha(payload.fecha_nacimiento)
    _validar_grado(payload.id_grado)
    if estudiante_repository.existe_dni(payload.dni):
        raise ConflictoDeNegocio("Ya existe una cuenta con ese DNI")

    return estudiante_repository.crear(
        {
            "dni": payload.dni,
            "nombres": payload.nombres.strip(),
            "apellidos": payload.apellidos.strip(),
            "fecha_nacimiento": payload.fecha_nacimiento,
            "clave": contrasena_service.hashear(payload.clave),
            "id_docente": id_docente,
            "id_grado": payload.id_grado,
        }
    )


# --- Importacion masiva (HUD03/HUD04) ---------------------------------------


def _numero_de_grado(grado: str | int) -> int:
    """"3", "3°" o 3 -> 3. Lanza ValueError si no es un numero de grado."""
    texto = str(grado).strip()
    coincidencia = _GRADO_IMPORTADO.match(texto)
    if coincidencia is None:
        raise ValueError("El grado debe ser un numero, con o sin °")
    return int(coincidencia.group(1))


def _validar_fila_importada(fila: FilaImportada, grado_existe) -> tuple[dict | None, str | None]:
    """Devuelve (datos limpios, None) o (None, motivo del rechazo)."""
    dni = fila.dni.strip()
    nombres = fila.nombres.strip()
    apellidos = fila.apellidos.strip()
    try:
        auth_service.validar_dni(dni)
        if not nombres:
            raise ValueError("Los nombres son obligatorios")
        if not apellidos:
            raise ValueError("Los apellidos son obligatorios")
        if len(nombres) > LARGO_MAX_NOMBRE or len(apellidos) > LARGO_MAX_NOMBRE:
            raise ValueError(f"Nombres y apellidos admiten hasta {LARGO_MAX_NOMBRE} caracteres")
        id_grado = _numero_de_grado(fila.grado)
    except ValueError as error:
        return None, str(error)
    if not grado_existe(id_grado):
        return None, f"El grado {id_grado} no existe"
    return {"dni": dni, "nombres": nombres, "apellidos": apellidos, "id_grado": id_grado}, None


def importar(filas: list[FilaImportada], id_docente: int) -> dict:
    """Upsert por DNI de la lista del docente, en una sola transaccion.

    - DNI nuevo: se crea con clave vacia (el estudiante la define al registrarse).
    - DNI del mismo docente: se actualizan nombres, apellidos y grado.
    - DNI de otro docente (o sin docente): la fila se rechaza con su motivo.
    Las filas invalidas se rechazan sin afectar a las demas; si la base falla,
    se revierte todo el lote.
    """
    rechazados: list[dict] = []
    grados: dict[int, bool] = {}

    def grado_existe(id_grado: int) -> bool:
        if id_grado not in grados:
            grados[id_grado] = grado_repository.existe_activo(id_grado)
        return grados[id_grado]

    validas: list[tuple[int, dict]] = []
    vistos: set[str] = set()
    for posicion, fila in enumerate(filas, start=1):
        numero = fila.fila or posicion
        datos, motivo = _validar_fila_importada(fila, grado_existe)
        if datos is not None and datos["dni"] in vistos:
            datos, motivo = None, "El DNI esta repetido en la lista"
        if datos is None:
            rechazados.append({"fila": numero, "dni": fila.dni.strip() or None, "motivo": motivo})
            continue
        vistos.add(datos["dni"])
        validas.append((numero, datos))

    creados = actualizados = 0
    with database.transaccion() as conexion:
        for numero, datos in validas:
            existente = estudiante_repository.obtener_por_dni(
                datos["dni"], conexion, bloquear=True
            )
            if existente is None:
                estudiante_repository.crear(
                    {**datos, "clave": CLAVE_PENDIENTE, "id_docente": id_docente}, conexion
                )
                creados += 1
            elif existente["id_docente"] != id_docente:
                motivo = (
                    "El DNI ya pertenece a otro docente"
                    if existente["id_docente"] is not None
                    else "El DNI ya esta registrado sin docente asignado"
                )
                rechazados.append({"fila": numero, "dni": datos["dni"], "motivo": motivo})
            else:
                estudiante_repository.actualizar_datos_importados(
                    existente["id_estudiante"],
                    datos["nombres"],
                    datos["apellidos"],
                    datos["id_grado"],
                    conexion,
                )
                actualizados += 1

    rechazados.sort(key=lambda r: r["fila"])
    return {"creados": creados, "actualizados": actualizados, "rechazados": rechazados}


def actualizar(id_estudiante: int, payload: EstudianteUpdate, id_docente: int) -> dict | None:
    """Edita un estudiante del docente; None si no existe o es de otro docente."""
    actual = estudiante_repository.obtener_por_id(id_estudiante)
    if _si_es_del_docente(actual, id_docente) is None:
        return None

    cambios = payload.model_dump(exclude_unset=True)
    if "fecha_nacimiento" in cambios:
        _validar_fecha(cambios["fecha_nacimiento"])
    if cambios.get("id_grado") is not None:
        _validar_grado(cambios["id_grado"])
    if "estado" in cambios and cambios["estado"] not in ESTADOS:
        raise ValueError("El estado debe ser AC o IN")
    if cambios.get("clave") is not None:
        auth_service.validar_clave(cambios["clave"])
        cambios["clave"] = contrasena_service.hashear(cambios["clave"])
    # Estos campos no admiten NULL: un null explicito se ignora.
    for campo in ("nombres", "apellidos", "clave", "id_grado", "estado"):
        if campo in cambios and cambios[campo] is None:
            del cambios[campo]

    return estudiante_repository.actualizar(id_estudiante, cambios)


def eliminar(id_estudiante: int, id_docente: int) -> bool:
    """Borrado logico (estado='IN'): el historial del estudiante se conserva.

    False si no existe o es de otro docente.
    """
    actual = estudiante_repository.obtener_por_id(id_estudiante)
    if _si_es_del_docente(actual, id_docente) is None:
        return False
    estudiante_repository.actualizar(id_estudiante, {"estado": "IN"})
    return True


def perfil(id_estudiante: int) -> dict | None:
    """Datos del estudiante + edad + contador de cupo (HUE13)."""
    estudiante = estudiante_repository.obtener_por_id(id_estudiante)
    if estudiante is None:
        return None
    return {
        **estudiante,
        "edad": calcular_edad(estudiante.get("fecha_nacimiento")),
        "descargas_activas": estudiante_libro_repository.contar_descargas_activas(
            id_estudiante
        ),
        "limite_descargas": LIMITE_DESCARGAS,
    }
