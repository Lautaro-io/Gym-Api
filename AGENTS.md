# AGENTS.md

Backend FastAPI para un gimnasio: ORM SQLAlchemy 2 sobre PostgreSQL, schemas Pydantic v2, auth con JWT. El front es otro repo (`GymSystem`, ver Notas del repo); sin CI; tests con pytest sobre SQLite en memoria (`.\\.venv\\Scripts\\python.exe -m pytest -q`, no necesita PostgreSQL). Tiene README y Alembic configurado.

## Comandos

- Ejecutar: `.\.venv\Scripts\python.exe -m uvicorn main:app --reload` (desde la raíz; el venv es `.venv`, Python 3.14).
- Instalar: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` (versiones fijadas).
- Verificar con `pytest -q` (fixtures en `tests/conftest.py`: 2 gimnasios, owner/profesor/cliente, admin de plataforma) y `/docs`. No hay linter ni typechecker.
- Chequeo de import: `.\.venv\Scripts\python.exe -c "import main; main.app.openapi()"`, pero esto se conecta a la BD (ver abajo).

## Entorno / gotchas de BD

- `.env` en la raíz es obligatorio. `db.py` falla sin `DATABASE_URL`; `security/jwt_service.py` falla sin `SECRET_KEY`. Copiar desde `.env.example`.
- La BD es **PostgreSQL** vía `postgresql+psycopg` (local: PostgreSQL 17 en `localhost:5432`, base `gym_api`; producción: Neon). Hasta dic-2026 fue SQL Server: los datos se copiaron con `scripts/copy_mssql_to_postgres.py` y `MSSQL_URL` en `.env` apunta a la base vieja solo para eso.
- `main.py` llama a `init_db()` al importar, así que la app no arranca (ni se puede importar) sin la base accesible.
- **Migraciones**: Alembic arranca en `0001_postgres` (esquema completo). Las de SQL Server están en `alembic/legacy_mssql/` (historial, Alembic no las lee). Correr `alembic upgrade head` **antes** de importar `main`; `create_all` solo crea tablas faltantes. Cambios de columnas: `alembic revision --autogenerate` y revisar el script; `alembic check` debe dar sin cambios.
- Los enums son `Enum(SomeEnum, native_enum=False)`: columnas de texto con el **NAME** del miembro (`ADMIN`, `PENDIENTE_HABILITACION`, `PECHO`), mientras que la API muestra el **value** en minúscula. El SQL crudo usa los nombres en mayúscula.
- `user` es palabra reservada también en Postgres: citarla como `"user"` en SQL crudo.

## Convenciones de arquitectura

- Flujo estricto: `controllers -> services -> repositories -> models`. Los controllers arman `Service(Repository(db))` por request y solo manejan lo HTTP.
- Los services reciben y devuelven entidades ORM y lanzan `HTTPException` (404/409) ellos mismos; los repositories solo hacen consultas + `commit`/`refresh` y reciben entidades ya construidas.
- Los PATCH en services usan `model_dump(exclude_unset=True)` + `setattr`.
- Los schemas viven en `schemas/`; solo los usan services/controllers, nunca los repositories.
- Registrar cada router nuevo en `main.py` y cada modelo nuevo en `models/__init__.py` (lo necesita `create_all`).
- Declarar rutas estáticas como `/me` **antes** de `/{id}` en el mismo router, o `/me` se interpreta como un id.

## Auth / permisos (multi-gimnasio)

- Roles: `admin` = plataforma (`gym_id` NULL), `gym_owner` = cuenta de cada gimnasio, `profesor`, `cliente` (todos con `gym_id`). Tabla `gym` (`slug` único, `active`).
- `POST /auth/login` recibe form data OAuth2 (`username=<email>`, `password=...`) y devuelve `access_token` + `refresh_token` (+ `expires_in`). Email inexistente o clave mala → **401** igual. `POST /auth/refresh` con `{"refresh_token"}` devuelve un par nuevo; el claim `type` impide usar uno por otro.
- `get_current_user` (`security/jwt_service.py`) además bloquea con 403 a usuarios `INACTIVO` y a gimnasios con `active=False`.
- Access y refresh llevan `pwh` (huella del hash de la clave): cambiar o restablecer la clave invalida los tokens anteriores. `PATCH /auth/password` devuelve el usuario + un par nuevo. El algoritmo es HS256 fijo en el código.
- Límite de intentos en memoria (`security/rate_limit.py`) en login, registro, refresh, forgot/reset y `/signup/trial` → 429. `conftest` lo resetea antes de cada test.
- CORS: `ALLOWED_ORIGINS` (sin definir = localhost:5173; `"*"` hace fallar el arranque). Health check de Render: `GET /health`.
- Registro: `POST /auth/register` exige `gym_slug`; crea `cliente` + `PENDIENTE_HABILITACION` en ese gimnasio. `POST /users` (gym_owner) da de alta profesor/cliente en su gimnasio.
- Guards en `security/permissions.py` (solo miran el rol): `require_admin`, `require_gym_owner`, `require_gym_owner_or_admin`, `require_profesor` (profesor + gym_owner), `require_staff` (profesor + gym_owner + admin).
- Alcance por gimnasio en `services/scope.py`: `gym_filter` para listados (admin sin filtro o `?gym_id=`), `ensure_same_gym` → **404** si el recurso es de otro gimnasio, `ensure_owner_or_staff` para rutinas. Los services reciben `current_user`; el `gym_id` nunca sale del body.
- Patrón: escrituras de users/payments/sport-profile = gym_owner; rutinas = profesor/gym_owner; lecturas = personal del gimnasio + admin (solo lectura). El admin solo edita/da de baja cuentas `gym_owner`, crea gimnasios (`/gyms`, `/gyms/{id}/owner`) y edita/borra ejercicios (catálogo global).
- **Prueba gratis/suscripción**: `gym.plan_status` (`TRIAL`/`ACTIVE`/`PAST_DUE`/`CANCELLED`) + `gym.trial_ends_at` (migración `b7e2d4c6a8f1`). Reglas en `services/subscription.py` (sin cron, se calcula por request). `POST /signup/trial` crea gym + owner y devuelve tokens. Prueba vencida o cancelada → **402** en `get_current_user`; `get_current_user_allow_unpaid` / `require_gym_owner_allow_unpaid` dejan pasar al gym_owner solo en login, refresh, `GET /users/me` y `GET /gyms/me`.
- `PATCH /users/{id}/rol` (gym_owner): solo `profesor` <-> `cliente`. `DELETE /users/{id}` es baja lógica; `DELETE /gyms/{id}` suspende el gimnasio.

- Imágenes de ejercicios: `services/media_storage.py` guarda en `MEDIA_ROOT` y `main.py` monta `/media` con StaticFiles. Los tests usan una carpeta temporal (conftest).

## Estado y huecos conocidos (no asumir lo que no está listado)

- `routine_exercise` está completo: router propio con `prefix="/routines"` y rutas anidadas `POST/GET /routines/{id}/exercises` y `PATCH/DELETE /routines/{id}/exercises/{re_id}` (`re_id` = id del renglón, no del ejercicio). `Create` no lleva `routine_id`; `Update` es parcial.
- `day` en `routine_exercise` es `DiaSemanaEnum` (`lunes`…`domingo`, minúscula y sin acento; `LUNES` → 422). `rest` está en segundos. Falta validar 409 por ejercicio repetido en rutina+día, 409 por `position` ocupada y renumerar `position` al borrar.
- `RoutineDetailResponse.exercises[]` trae el `exercise` anidado y usa `selectinload` (3 consultas por rutina); no hay lazy loading en los GET de rutinas.
- Los pagos están en `/payment` (singular), con `amount` `Numeric`/`Decimal` (se serializa como string); solo POST/GET, no hay PATCH ni DELETE.
- `PATCH /users/me` existe (el cliente edita sus datos). No hay paginación/filtros salvo `GET /exercises?muscular_group=`. Hay seeds: `seed_exercises.py` (no hay seed de usuarios ni de rutinas).
- **Multi-gimnasio implementado** (ver Auth / permisos). Seeds: `seed_admin.py` (admin de plataforma) y `seed_demo.py` (gimnasios `centro` y `norte`, clave `Demo1234!`). La sección multi-gimnasio de `MEMORY.md` usa nombres viejos (`owner`/`admin`): está desactualizada.
- `MEMORY.md`, `plan.md` y `req.md` son contexto útil pero no están trackeados y en parte están desactualizados. Confiar en el código antes que en esos archivos. `TASKS.md` es un checklist de otra tanda y su punto 5 (`routine_exercise`) ya está resuelto.

## Notas del repo

- `AGENTS.md`, `CLAUDE.md` (importa este archivo) y `GYM.md` (arquitectura y el *por qué*) están trackeados; `MEMORY.md`, `plan.md`, `req.md` y `TASKS.md` siguen en `.gitignore` (notas locales).
- Remoto: `github.com/Lautaro-io/Gym-Api`, rama principal `master`.
- Front que consume esta API: `GymSystem` (`github.com/Lautaro-io/systemgym-front`, local en `C:\Users\chela\OneDrive\Documentos\GymSystem`, con su propio `AGENTS.md`). Los cambios suelen ir en ramas con el mismo nombre en los dos repos.

## Preferencias del usuario (válidas con cualquier cuenta)

- Respuestas **cortas**; se pierde con textos largos. Español.
- Trabaja habitualmente en **modo plan**: el usuario programa a mano y pide ayuda de lógica/diseño (qué tocar, dónde, por qué). Escribir o modificar archivos **solo cuando lo pide explícitamente**; mostrar código solo si lo pide.
- Entrega: si pide commit + push, pushear a la rama de trabajo y abrir una PR; **nunca** pushear ni mergear directo a `master`. Preguntar antes si el pedido menciona merge.
- Nombres de roles: `admin` = plataforma, `gym_owner` = cuenta del gimnasio (el `MEMORY.md` local usa los nombres viejos `owner`/`admin`).
