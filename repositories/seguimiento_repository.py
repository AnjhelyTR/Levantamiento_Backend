"""Seguimiento y notificaciones: SQL parametrizado, sin lógica de calificación."""

from repositories import database

_LECTURA = """SELECT el.id_estudiante,
    COALESCE(SUM(LEAST(GREATEST(el.paginas_leidas,0),GREATEST(l.total_paginas,0))),0) paginas_leidas,
    COALESCE(SUM(GREATEST(l.total_paginas,0)),0) paginas_totales,
    COUNT(*) libros_iniciados
    FROM estudiante_libro el JOIN libro l ON l.id_libro=el.id_libro
    GROUP BY el.id_estudiante"""


def progreso(id_estudiante):
    return database.consultar_uno(
        "SELECT * FROM (" + _LECTURA + ") p WHERE p.id_estudiante=%s",
        (id_estudiante,),
    ) or {"paginas_leidas": 0, "paginas_totales": 0, "libros_iniciados": 0}


def estudiantes(id_docente):
    return database.consultar("""SELECT e.id_estudiante,e.nombres,e.apellidos,
        COALESCE(p.paginas_leidas,0) paginas_leidas,
        COALESCE(p.paginas_totales,0) paginas_totales,
        COALESCE(p.libros_iniciados,0) libros_iniciados,
        r.aciertos,r.total
        FROM estudiante e LEFT JOIN (""" + _LECTURA + """) p ON p.id_estudiante=e.id_estudiante
        LEFT JOIN (
            SELECT c.id_estudiante,MAX(r.id_resultado) id_resultado
            FROM resultado_cuestionario r JOIN cuestionario c ON c.id_cuestionario=r.id_cuestionario
            GROUP BY c.id_estudiante
        ) ultimo ON ultimo.id_estudiante=e.id_estudiante
        LEFT JOIN resultado_cuestionario r ON r.id_resultado=ultimo.id_resultado
        WHERE e.id_docente=%s AND e.estado='AC'
        ORDER BY e.apellidos,e.nombres,e.id_estudiante""", (id_docente,))


def registrar_resultado(id_cuestionario, intento, aciertos, total, conexion):
    _, id_resultado = database.ejecutar("""INSERT INTO resultado_cuestionario
        (id_cuestionario,intento,aciertos,total) VALUES (%s,%s,%s,%s)""",
        (id_cuestionario,intento,aciertos,total), conexion)
    # Solo el docente vinculado en el momento de responder recibe el aviso.
    database.ejecutar("""INSERT INTO notificacion_docente(id_docente,id_resultado)
        SELECT e.id_docente,%s FROM estudiante e
        JOIN cuestionario c ON c.id_estudiante=e.id_estudiante
        JOIN docente d ON d.id_docente=e.id_docente AND d.estado='AC'
        WHERE c.id_cuestionario=%s""", (id_resultado,id_cuestionario), conexion)


def notificaciones(id_docente):
    return database.consultar("""SELECT n.id_notificacion,n.leida_en,
        r.intento,r.aciertos,r.total,r.creado_en,
        e.id_estudiante,CONCAT_WS(' ',e.nombres,e.apellidos) estudiante,
        l.titulo libro
        FROM notificacion_docente n
        JOIN resultado_cuestionario r ON r.id_resultado=n.id_resultado
        JOIN cuestionario c ON c.id_cuestionario=r.id_cuestionario
        JOIN estudiante e ON e.id_estudiante=c.id_estudiante
        JOIN libro l ON l.id_libro=c.id_libro
        WHERE n.id_docente=%s ORDER BY n.id_notificacion DESC""", (id_docente,))


def marcar_leida(id_docente, id_notificacion):
    # Bloqueo y filtro de destinatario: no expone ni modifica avisos ajenos.
    with database.transaccion() as conexion:
        row = database.consultar_uno("""SELECT id_notificacion FROM notificacion_docente
            WHERE id_docente=%s AND id_notificacion=%s FOR UPDATE""",
            (id_docente,id_notificacion), conexion)
        if not row:
            return False
        database.ejecutar("""UPDATE notificacion_docente SET leida_en=COALESCE(leida_en,NOW())
            WHERE id_docente=%s AND id_notificacion=%s""",
            (id_docente,id_notificacion), conexion)
        return True
