# GYM.md — Contexto y arquitectura del sistema

Documento de referencia del backend. Para instalación, endpoints y ejemplos de uso está el `README.md`; acá está el *por qué* y *cómo está armado*.

## 1. Qué es

`GymApi` es una API REST para administrar un gimnasio: usuarios con roles, perfiles deportivos, catálogo de ejercicios, rutinas armadas por día y pagos con vencimiento de membresía.

- **Alcance actual:** multi-gimnasio (varios gimnasios aislados por `user.gym_id`), sin frontend, sin app móvil. Todo se consume vía HTTP/JSON y se prueba desde Swagger (`/docs`) o `curl`.
- **Estado:** funcional en desarrollo. No hay CI ni despliegue configurado.

## 2. Actores

| Rol | Quién es | Qué puede hacer |
|---|---|---|
| `admin` | Administrador de la plataforma (sin gimnasio) | Crea/edita/suspende gimnasios y crea sus cuentas `gym_owner`. Lee todo (filtra con `?gym_id=`), pero no opera dentro de un gimnasio. Edita/borra el catálogo global de ejercicios. |
| `gym_owner` | Cuenta de un gimnasio | Todo dentro de su gimnasio: altas, habilitaciones, roles profesor/cliente, perfiles, pagos y rutinas. |
| `profesor` | Entrenador de un gimnasio | Lee socios y perfiles de su gimnasio; gestiona rutinas y ejercicios de rutina. |
| `cliente` | Socio | Solo lo propio (`/me`). |

Reglas transversales:

- El registro público exige `gym_slug` y crea `cliente` en `pendiente_habilitacion` en ese gimnasio.
- Un recurso de otro gimnasio responde 404. El `gym_id` sale siempre del usuario logueado.
- Usuario `inactivo` o gimnasio suspendido → 403 aunque el token sea válido.
- `routine`, `payment` y `sport_profile` no tienen `gym_id`: el gimnasio se deriva del `user` con un join.

## 3. Stack

| Pieza | Elección | Notas |
|---|---|---|
| Lenguaje | Python 3.14 | venv local en `.venv` |
| Framework HTTP | FastAPI 0.141.1 | routers por dominio, docs automáticas en `/docs` |
| ORM | SQLAlchemy 2.0.53 | modo `Query` clásico, `declarative_base` |
| Driver | `pyodbc` 5.3.0 | + **ODBC Driver 18 for SQL Server** instalado en el SO |
| Validación | Pydantic 2.13.5 | schemas de request/response separados de los modelos |
| Auth | `PyJWT` + `pwdlib[argon2]` | JWT HS256 (access + refresh), hash Argon2 |
| Migraciones | Alembic 1.20.1 | baseline + un cambio de columna |
| Tests | pytest + `TestClient` | SQLite en memoria, no requiere SQL Server |

## 4. Motor de base de datos

**SQL Server** (Express local en desarrollo), accedido por SQLAlchemy con el dialecto `mssql+pyodbc` y autenticación de Windows:

```env
DATABASE_URL="mssql+pyodbc://@localhost\SQLEXPRESS/gym_api?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes&TrustServerCertificate=yes"
```

- `db.py` lee `DATABASE_URL` del `.env`, crea `engine`, `SessionLocal` y `Base`. Si falta la variable, la app no arranca.
- `TrustServerCertificate=yes` es necesario porque el driver 18 cifra por defecto y el certificado del SQL Server local es autofirmado.
- `main.py` llama a `init_db()` al importarse → `Base.metadata.create_all()`. La app **no se puede importar sin base accesible**.
- `create_all` solo crea tablas faltantes; nunca altera columnas existentes. Los cambios de esquema van por Alembic.

Consecuencias prácticas del motor:

- **Enums**: `Enum(SomeEnum)` guarda el *nombre* del miembro (`ADMIN`, `PENDIENTE_HABILITACION`, `PECHO`), mientras que la API expone el *valor* en minúscula (`admin`, `pendiente_habilitacion`, `pecho`). Todo SQL manual debe usar mayúsculas; un valor en minúscula en la columna rompe el ORM con 500.
- **`user` es palabra reservada** en SQL Server: en SQL crudo va como `[user]`.
- **Importes**: `payment.amount` es `NUMERIC(10,2)`. Pydantic lo serializa como string (`"1500.50"`) para no perder precisión en JSON.
- **Ids**: `INTEGER` con `Identity` generada por SQL Server (no hay secuencias propias).

En tests el motor se sustituye por **SQLite en memoria** (`tests/conftest.py` pisa `db.engine`/`SessionLocal` antes de importar `main` y fuerza `DATABASE_URL=sqlite://`), por eso la suite corre sin SQL Server.

## 5. Arquitectura en capas

Flujo estricto y unidireccional:

```
HTTP  →  controllers  →  services  →  repositories  →  models (ORM)
                ↑             ↑
            schemas       security
```

| Capa | Carpeta | Responsabilidad | Reglas |
|---|---|---|---|
| Controllers | `controllers/` | Routers FastAPI. Reciben HTTP, eligen dependencias (auth/permisos, sesión), arman `Service(Repository(db))` por request y devuelven el schema. | Sin lógica de negocio. No tocan el ORM más allá de pasarlo. |
| Services | `services/` | Reglas de negocio y validaciones. Reciben y devuelven entidades ORM. Lanzan `HTTPException` (404/403/409/422). | Única capa que decide errores de dominio. |
| Repositories | `repositories/` | Consultas SQLAlchemy + `commit`/`refresh`. Reciben entidades ya construidas. | No conocen schemas Pydantic, no lanzan HTTPException, no validan negocio. |
| Models | `models/` | Tablas, columnas, relaciones y enums. | Sin lógica. Se registran en `models/__init__.py` para que `create_all` las vea. |
| Schemas | `schemas/` | Contratos Pydantic de entrada/salida. | Solo los usan controllers/services. `from_attributes=True` para leer del ORM. |
| Security | `security/` | JWT (`jwt_service.py`) y guards por rol (`permissions.py`). | `get_current_user` valida token y carga el `User`; `require_admin` / `require_profesor` son dependencias. |

Por qué así: el controller queda reemplazable (podría migrarse a otro transporte), el service es testeable sin HTTP y el repository concentra el SQL. El costo es más archivos por feature y el paso manual del `db`.

### Flujo de una request (ejemplo real)

`GET /routines/7` como cliente:

1. `get_current_user` decodifica el JWT, saca `sub` (id), busca el `User` y lo inyecta. Falla con 401 si el token es inválido/vencido o el usuario no existe.
2. `RoutineController.get_routine` instancia `RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))`.
3. `RoutineService.get_routine(7, current_user)` busca la rutina (`selectinload` de ejercicios y su catálogo). Si no existe → 404; si `routine.user_id != current_user.id` y el rol no es profesor/admin → 403.
4. El `RoutineDetailResponse` serializa la entidad ORM y FastAPI responde 200.

## 6. Modelo de datos

```mermaid
erDiagram
    USER ||--o{ SPORT_PROFILE : "tiene"
    USER ||--o{ ROUTINE : "tiene"
    USER ||--o{ PAYMENT : "paga"
    ROUTINE ||--o{ ROUTINE_EXERCISE : "contiene"
    EXERCISE ||--o{ ROUTINE_EXERCISE : "aparece en"
```

| Tabla | Columnas principales | Relaciones / reglas |
|---|---|---|
| `user` | `id`, `dni` (unique), `email` (unique), `phone` (unique), `hashed_password`, `rol`, `state`, `register_date` | Raíz del modelo. Baja **lógica** (`state=inactivo`). |
| `sport_profile` | `user_id`, `goal`, `level`, `days_per_week`, `session_duration`, `age`, `injuries`, `trainer_tracking`, `created_at` | N perfiles por usuario. Solo se crea si `state=habilitado_entrenar`. |
| `exercise` | `id`, `name`, `description`, `muscular_group` | Catálogo global, no por usuario. Nombre único validado en el service (409). |
| `routine` | `id`, `user_id`, `date_generated`, `state` | Pertenece a un usuario; `state` es activa/inactiva. |
| `routine_exercise` | `routine_id`, `exercise_id`, `day`, `sets`, `repetitions` (texto: admite `"8-12"`), `position`, `rest` (segundos) | Renglón de rutina. `day` es `DiaSemanaEnum` en minúscula sin acento. |
| `payment` | `user_id`, `amount` `NUMERIC(10,2)`, `payment_method`, `payment_date`, `expiration_date` | La membresía se deriva del pago con `expiration_date` más lejana. |

Borrados en cascada: `user` → `sport_profile`/`routine`/`payment`, y `routine` → `routine_exercise` (`cascade="all, delete-orphan"`).

## 7. Seguridad

- **Login**: `POST /auth/login` con form data OAuth2. Devuelve `{access_token, refresh_token, token_type, expires_in}`. Ambos son JWT HS256 con `sub = user.id` y claim `type` (`access`/`refresh`). Access: `ACCESS_TOKEN_EXPIRE_MINUTES` (30); refresh: `REFRESH_TOKEN_EXPIRE_DAYS` (7). `POST /auth/refresh` canjea el refresh por un par nuevo.
- **Contraseñas**: hash Argon2 vía `pwdlib`; nunca se devuelven ni se loguean.
- **Autorización**: dependencias de FastAPI, no middleware. `require_admin` exige rol admin; `require_profesor` acepta profesor **y** admin.
- **Ownership**: las rutas `/me` usan `current_user.id` y nunca un `user_id` del body. Las lecturas por id de rutinas validan dueño o rol profesor/admin (403).
- **Pagos**: alta, listado, detalle, estado de cualquier socio y baja (`DELETE /payment/{id}`) son admin-only. El socio solo ve lo suyo en `/payment/me`.
- **CORS**: solo los orígenes de `ALLOWED_ORIGINS` (sin definir: localhost:5173). `"*"` hace fallar el arranque.
- **Límite de intentos** (`security/rate_limit.py`, en memoria, una sola instancia): login 10/min por IP y 10 cada 15 min por email; registro 10/h, prueba gratis 5/h, olvidé mi clave 5/h por IP y 3/h por email, reset 10 cada 15 min, refresh 30/min. Responde 429 con `Retry-After`.
- **Sesiones atadas a la clave**: access y refresh llevan `pwh` (huella del hash). Cambiar o restablecer la clave invalida todos los tokens anteriores; `PATCH /auth/password` devuelve un par nuevo para la sesión actual. Los tokens viejos sin `pwh` se aceptan hasta que vencen.

## 8. Esquema y migraciones

- Alembic está configurado en `alembic.ini` + `alembic/env.py` (toma `DATABASE_URL` del `.env`).
- `71888d10d80f` es el **baseline**: su `upgrade()`/`downgrade()` son `pass` porque la base ya existía. Por eso `alembic downgrade base` **no borra nada**.
- `f3a2f54a633e` convierte `payment.amount` a `NUMERIC(10,2)` (aplicada).
- Para cambios de columnas: `alembic revision --autogenerate -m "..."` y **revisar el script a mano**.
- Drift conocido que autogenerate detecta y **no** hay que migrar: `user.active`, `sport_profile.created_at` y la representación del enum `user.state`.
- Para dejar la base como los modelos (entorno de exposición/demo): `drop_all` + `create_all` y volver a correr los seeds. `alembic_version` sobrevive porque no está en `Base.metadata`.

## 9. Estructura del repo

```
GymApi/
├── main.py               # app FastAPI: init_db() + include_router de cada controller
├── db.py                 # engine, SessionLocal, Base, init_db(), get_db()
├── controllers/          # capa HTTP (auth, users, sport_profiles, exercises, routines, routine_exercises, payment)
├── services/             # lógica de negocio
├── repositories/         # consultas y persistencia
├── models/               # ORM (user, sport_profile, exercise, routine, routine_exercise, payment) + enums
├── schemas/              # Pydantic (create/update/response)
├── security/             # jwt_service.py, permissions.py
├── alembic/              # migraciones versionadas
├── tests/                # pytest sobre SQLite en memoria
├── seed_admin.py         # primer admin idempotente
├── seed_exercises.py     # catálogo inicial idempotente (~47 ejercicios)
├── requirements.txt      # versiones fijadas
└── .env.example
```

## 10. Configuración y operación

`.env` obligatorio en la raíz (copiar de `.env.example`):

| Variable | Uso |
|---|---|
| `DATABASE_URL` | conexión SQLAlchemy a PostgreSQL. Sin ella, `db.py` falla. |
| `SECRET_KEY` | firma del JWT. Sin ella, `jwt_service.py` falla. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | vida del token (30 por defecto). |

Comandos:

```powershell
# Servidor de desarrollo
.\.venv\Scripts\python.exe -m uvicorn main:app --reload

# Tests (no requieren SQL Server)
.\.venv\Scripts\python.exe -m pytest -q

# Seeds
.\.venv\Scripts\python.exe seed_exercises.py
.\.venv\Scripts\python.exe seed_admin.py   # admin@gymsass.com / Admin1234!
```

No hay linter, typechecker ni pipeline de CI configurados.

## 11. Decisiones y deuda técnica

Decisiones deliberadas:

- Capas explícitas con repositories propios en vez de usar el ORM directo en los services: mantiene el SQL en un solo lugar y permite cambiar consultas sin tocar reglas.
- Baja lógica de usuarios para no perder historial de pagos y rutinas.
- Enums como `Enum(SomeEnum)` (nombre en BD, valor en API) en lugar de strings libres.
- Tests con SQLite en memoria para poder correr la suite sin infraestructura.

Deuda / huecos:

- Sin paginación ni filtros (salvo `GET /exercises?muscular_group=`).
- No hay bloqueo por intentos fallidos ni revocación de refresh tokens.
- Falta validar `position`/ejercicio repetido al reordenar y un renumerado más fino al borrar.
- `main.py` sigue usando `create_all` al importar; lo ideal a futuro es quitarlo y depender solo de Alembic.
- `MEMORY.md`, `plan.md`, `req.md` y `TASKS.md` son notas de trabajo, parcialmente desactualizadas; la fuente de verdad es el código.

## 12. Nota sobre git

`.gitignore` ignora `*.md`, incluido este archivo. Para versionarlo: `git add -f GYM.md`.
