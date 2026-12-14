"""Recorrido HTTP con usuarios temporales; no toca cuentas existentes."""
import json
import secrets
import urllib.error
import urllib.request
from uuid import uuid4

from repositories import database

BASE = 'http://127.0.0.1:8000'


def pedir(path, body=None, token=None, method=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(BASE + path, headers=headers, method=method,
        data=json.dumps(body).encode() if body is not None else None)
    try:
        response = urllib.request.urlopen(request, timeout=15)
    except urllib.error.HTTPError as error:
        return error.code, None
    with response:
        raw = response.read()
        return response.status, json.loads(raw) if raw else None


def main():
    emails = [f'verificacion.{uuid4().hex}@gmail.com' for _ in range(2)]
    dni = None
    while dni is None or database.consultar_uno('SELECT id_estudiante FROM estudiante WHERE dni=%s',(dni,)):
        dni = str(secrets.randbelow(90_000_000) + 10_000_000)
    try:
        profesores = []
        for email in emails:
            status, user = pedir('/api/auth/docente/registro', {
                'nombres': 'Verificacion', 'apellidos': 'Temporal',
                'correo': email, 'contrasena': secrets.token_urlsafe(20),
            })
            assert status == 201, status
            profesores.append(user)
        status, grados = pedir('/api/grado')
        assert status == 200 and grados
        status, estudiante = pedir('/api/auth/estudiante/registro', {
            'dni': dni, 'clave': '13579246', 'nombres': 'Prueba',
            'apellidos': 'Temporal', 'id_grado': grados[0]['id_grado'],
        })
        assert status == 201, status
        token = estudiante['token']
        docente = profesores[0]['token']
        otro = profesores[1]['token']
        assert pedir('/api/seguimiento',token=token)[0] == 403
        assert pedir('/api/seguimiento')[0] == 401
        assert pedir('/api/estudiante/vincular', {'dni':dni},docente)[0] == 200
        status, estadistica = pedir('/api/estudiante/estadistica',token=token)
        assert status == 200 and estadistica['porcentaje_avance'] == 0
        status, catalogo = pedir('/api/libro',token=token)
        assert status == 200 and catalogo['libros']
        libro = next(l for l in catalogo['libros'] if l['total_paginas'] > 0)
        book = libro['id_libro']
        assert pedir(f'/api/libro/{book}/descargar',{},token)[0] == 201
        for pagina in range(1,libro['total_paginas'] + 1):
            status, _ = pedir(f'/api/estudiante_libro/{book}/lectura',{
                'numero_pagina':pagina,'segundos':120,
            }, token)
            assert status == 201,status
            if pagina == 1:
                _, avance = pedir('/api/estudiante/estadistica',token=token)
                assert avance['porcentaje_avance'] == round(100/libro['total_paginas'],2)
        _, cuestionario = pedir(f'/api/libro/{book}/cuestionario',token=token)
        assert cuestionario and cuestionario['total'] == 3
        preguntas = cuestionario['preguntas']
        correctas = {r['id_pregunta']: r['id_opcion'] for r in database.consultar('''
            SELECT p.id_pregunta,o.id_opcion FROM pregunta p
            JOIN opcion o ON o.id_pregunta=p.id_pregunta
            WHERE p.id_cuestionario=%s AND o.es_correcta=1''',
            (cuestionario['id_cuestionario'],))}
        for aciertos,nivel in [(0,'bajo'),(2,'intermedio'),(3,'alto')]:
            respuestas = []
            for index,pregunta in enumerate(preguntas):
                opcion = correctas[pregunta['id_pregunta']] if index < aciertos else next(
                    o['id_opcion'] for o in pregunta['opciones'] if o['id_opcion'] != correctas[pregunta['id_pregunta']])
                respuestas.append({'id_pregunta':pregunta['id_pregunta'],'id_opcion':opcion})
            status, resultado = pedir(f"/api/cuestionario/{cuestionario['id_cuestionario']}/responder",
                {'respuestas':respuestas},token)
            assert status == 200,status
            assert resultado['nota'] == round(aciertos*20/3,2) and resultado['nivel'] == nivel
            assert resultado['copas_ganadas'] == (5 if aciertos == 0 else 0)
        _, resumen = pedir('/api/seguimiento',token=docente)
        assert resumen['sin_leer'] == 3
        assert [a['nivel'] for a in resumen['notificaciones']] == ['alto','intermedio','bajo']
        assert resumen['estudiantes'][0]['porcentaje_avance'] == 100
        assert resumen['estudiantes'][0]['ultima_nota'] == 20
        _, ajeno = pedir('/api/seguimiento',token=otro)
        assert ajeno['notificaciones'] == [] and ajeno['estudiantes'] == []
        aviso = resumen['notificaciones'][0]['id_notificacion']
        ruta = f'/api/seguimiento/notificacion/{aviso}/leida'
        assert pedir(ruta,token=otro,method='PUT')[0] == 404
        assert pedir(ruta,token=docente,method='PUT')[0] == 204
        assert pedir(ruta,token=docente,method='PUT')[0] == 204
        assert pedir('/api/seguimiento',token=docente)[1]['sin_leer'] == 2
        assert pedir(f'/api/estudiante_libro/{book}',token=token,method='DELETE')[0] == 204
        assert pedir('/api/estudiante/estadistica',token=token)[1]['porcentaje_avance'] == 100
        print('OK: progreso 0-100%, notas bajo/intermedio/alto, notificaciones persistidas, permisos y lectura de avisos.')
    finally:
        with database.transaccion() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT id_estudiante FROM estudiante WHERE dni=%s',(dni,))
                student = cursor.fetchone()
                if student:
                    sid = student['id_estudiante']
                    cursor.execute('''DELETE n FROM notificacion_docente n
                        JOIN resultado_cuestionario r ON r.id_resultado=n.id_resultado
                        JOIN cuestionario c ON c.id_cuestionario=r.id_cuestionario
                        WHERE c.id_estudiante=%s''',(sid,))
                    cursor.execute('''DELETE r FROM resultado_cuestionario r JOIN cuestionario c
                        ON c.id_cuestionario=r.id_cuestionario WHERE c.id_estudiante=%s''',(sid,))
                    cursor.execute('''DELETE o FROM opcion o JOIN pregunta p ON p.id_pregunta=o.id_pregunta
                        JOIN cuestionario c ON c.id_cuestionario=p.id_cuestionario WHERE c.id_estudiante=%s''',(sid,))
                    cursor.execute('''DELETE p FROM pregunta p JOIN cuestionario c
                        ON c.id_cuestionario=p.id_cuestionario WHERE c.id_estudiante=%s''',(sid,))
                    for table in ('cuestionario','estudiante_libro','estudiante_juego'):
                        cursor.execute(f'DELETE FROM {table} WHERE id_estudiante=%s',(sid,))
                    cursor.execute("DELETE FROM sesion WHERE tipo_usuario='ES' AND id_usuario=%s",(sid,))
                    cursor.execute('DELETE FROM estudiante WHERE id_estudiante=%s AND dni=%s',(sid,dni))
                for email in emails:
                    cursor.execute('SELECT id_docente FROM docente WHERE correo=%s',(email,))
                    docente = cursor.fetchone()
                    if docente:
                        cursor.execute("DELETE FROM sesion WHERE tipo_usuario='DO' AND id_usuario=%s",(docente['id_docente'],))
                        cursor.execute('DELETE FROM docente WHERE correo=%s',(email,))
        print('Retirados únicamente los datos temporales de esta verificación.')


if __name__ == '__main__':
    main()
