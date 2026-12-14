# Booki — Backend (Python / FastAPI)

API REST del proyecto **Booki**, con **MySQL / MariaDB** y **sin ORM**: todas las
consultas a la base de datos son **SQL puro** y viven obligatoriamente en
`repositories/`.

La ampliación de avance porcentual y avisos de notas se prepara con
`.\.venv\Scripts\python.exe aplicar_seguimiento.py` antes de iniciar la API.
Ver [seguimiento-y-notificaciones.md](../docs/specs/02-features/seguimiento-y-notificaciones.md).

## Estructura

```
backend/
├── main.py               # Entrada de la app (FastAPI, CORS, .env, handlers)
├── .env                  # Configuración backend <-> base de datos (no va a git)
├── pyproject.toml        # Dependencias (uv)
├── apis/                 # Capa HTTP: rutas/params, sin lógica de negocio
│   ├── health.py
│   └── estudiantes.py
├── services/             # Reglas de negocio
│   ├── sistema_service.py
│   ├── estudiante_service.py
│   └── contrasena_service.py
├── repositories/         # Acceso a datos en SQL PURO (prohibido ORM)
│   ├── database.py       # Conexión leída desde .env + DDL del esquema
│   └── estudiante_repository.py
└── schemas/              # Modelos Pydantic de request/response
    └── estudiante.py
```

Regla de flujo: **`apis/` → `services/` → `repositories/` → MySQL**.
Los endpoints nunca hablan SQL y los repositorios nunca entienden de HTTP.

## Configuración (`.env`)

Crea `backend/.env` a mano (no hay archivo plantilla) con estas variables y ajusta
tus valores:

| Variable         | Descripción                          | Ejemplo     |
| ---------------- | ------------------------------------ | ----------- |
| `API_HOST`       | Host del servidor                    | `0.0.0.0`   |
| `API_PORT`       | Puerto del servidor                  | `8000`      |
| `CORS_ORIGINS`   | Orígenes permitidos (Flutter Web)    | `*`         |
| `DB_HOST`        | Host de MySQL/MariaDB                | `localhost` |
| `DB_PORT`        | Puerto de la base de datos           | `3306`      |
| `DB_NAME`        | Nombre de la base de datos           | `booki`     |
| `DB_USER`        | Usuario                              | `root`      |
| `DB_PASSWORD`    | Contraseña                           | `secret`    |
| `DB_CHARSET`     | Charset                              | `utf8mb4`   |
| `DB_AUTOCOMMIT`  | Autocommit de las consultas          | `false`     |
| `DB_CONNECT_TIMEOUT` | Timeout de conexión (segundos)    | `10`        |

Al arrancar, `main.py` ejecuta `init_schema()`, que crea la base de datos y la
tabla `estudiantes` si no existen (DDL en puro SQL).

## Ejecutar

```powershell
# 1) dependencias
uv sync

# 2) servidor (nunca con --reload)
uv run python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

- Documentación interactiva: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/api/health>

## Endpoints existentes

| Método | Ruta                      | Descripción                              |
| ------ | ------------------------- | ---------------------------------------- |
| GET    | `/api/health`             | Estado del API y de la conexión con la BD |
| GET    | `/api/estudiantes`        | Lista (`?estado=AC` / `?estado=IN`)       |
| GET    | `/api/estudiantes/{id}`   | Detalle de un estudiante                  |
| POST   | `/api/estudiantes`        | Crea un estudiante                        |
| PUT    | `/api/estudiantes/{id}`   | Actualiza un estudiante                   |
| DELETE | `/api/estudiantes/{id}`   | Elimina un estudiante                     |

> Los endpoints devuelven los mismos campos que consume Flutter
> (`id_estudiante`, `dni`, `nombres`, `apellidos`, `fecha_nacimiento`,
> `id_grado`, `estado`, `cantidad_copas`).

## Reglas del proyecto

1. **Sin ORM**: nada de SQLAlchemy, Tortoise, etc. Solo SQL en `repositories/`.
2. Siempre **consultas parametrizadas** (`%s`) para evitar inyección SQL.
3. Agregar un feature nuevo = crear `schema` + `repository` + `service` + `router`
   (una historia de usuario por feature).
