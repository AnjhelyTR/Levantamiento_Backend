"""Calificaciones y avance: reglas compartidas por estudiante y docente."""

from repositories import seguimiento_repository


def calificar(aciertos, total):
    if total <= 0 or not 0 <= aciertos <= total:
        raise ValueError("El cuestionario debe tener preguntas y un puntaje válido")
    nota = round(20 * aciertos / total, 2)
    return {"nota": nota, "nivel": "bajo" if nota < 11 else "intermedio" if nota < 16 else "alto"}


def avance(fila):
    total = int(fila["paginas_totales"])
    leidas = max(0, min(int(fila["paginas_leidas"]), total))
    return {
        "paginas_leidas": leidas,
        "paginas_totales": total,
        "libros_iniciados": int(fila["libros_iniciados"]),
        "porcentaje_avance": round(100 * leidas / total, 2) if total > 0 else 0,
    }


def progreso(id_estudiante):
    return avance(seguimiento_repository.progreso(id_estudiante))


def marcar_leida(id_docente, id_notificacion):
    return seguimiento_repository.marcar_leida(id_docente,id_notificacion)


def resumen_docente(id_docente):
    estudiantes = []
    for row in seguimiento_repository.estudiantes(id_docente):
        calificacion = calificar(row["aciertos"],row["total"]) if row["total"] else {"nota": None,"nivel": None}
        estudiantes.append({
            "id_estudiante": row["id_estudiante"],
            "nombre": f"{row['nombres']} {row['apellidos']}",
            **avance(row), "ultima_nota": calificacion["nota"], "ultimo_nivel": calificacion["nivel"],
        })
    avisos = [{**row, **calificar(row["aciertos"],row["total"])}
              for row in seguimiento_repository.notificaciones(id_docente)]
    return {"estudiantes": estudiantes,"notificaciones": avisos,
            "sin_leer": sum(row["leida_en"] is None for row in avisos)}
