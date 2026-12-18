# GymApi

API REST multi-gimnasio: una plataforma que aloja varios gimnasios, cada uno con sus socios, roles, perfiles deportivos, ejercicios, rutinas y pagos.

Backend construido con **FastAPI + SQLAlchemy 2** sobre **PostgreSQL**, con autenticación **JWT** y autorización por roles.

## Características

- Varios gimnasios en la misma plataforma, con datos aislados entre sí.
- Registro y login con JWT (OAuth2 password flow): access token corto + refresh token.
- Roles `admin` (plataforma), `gym_owner` (cada gimnasio), `profesor` y `cliente`.
- Asignación de roles y habilitación para entrenar.
- Baja lógica de usuarios (conserva pagos, rutinas e historial).
- Perfiles deportivos por socio (objetivo, nivel, días por semana, lesiones, etc.).
- Catálogo de ejercicios por grupo muscular, con carga masiva desde un script.
- Rutinas asignadas a socios, con ejercicios, series, repeticiones, descansos y orden.
- Registro de pagos e historial por socio.
- Consulta del estado de la membresía (vigente o vencida) y días restantes.
- Scripts de carga inicial: admin de plataforma, gimnasios de demo y catálogo de ejercicios.

## Tecnologías

| Componente | Versión / Detalle |
|---|---|
| Python | 3.14 |
| FastAPI | 0.141.1 |
| SQLAlchemy | 2.0.53 |
| PostgreSQL | vía `psycopg` 3 (Neon en producción) |
| Pydantic | v2 |
| Autenticación | JWT (`PyJWT`) + hash de contraseñas (`pwdlib`/Argon2) |

## Requisitos

- Python 3.14.
- PostgreSQL 17 (local para desarrollo; [Neon](https://neon.tech) en producción).
- Git.

## Instalación

```bash
git clone https://github.com/Lautaro-io/Gym-Api.git
cd Gym-Api
```

Crear y activar el entorno virtual:

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

Instalar dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Configuración

Copiar el archivo de ejemplo y completar las variables:

```powershell
copy .env.example .env
```

```bash
cp .env.example .env
```

Contenido esperado de `.env`:

```env
DATABASE_URL="postgresql+psycopg://postgres:<clave>@localhost:5432/gym_api"
SECRET_KEY="cambia-esta-clave-por-una-segura"
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

- `DATABASE_URL`: cadena de conexión de SQLAlchemy a PostgreSQL (driver `psycopg`).
- Las variables de producción (CORS, mails, media) están comentadas en `.env.example`.
- `SECRET_KEY`: clave usada para firmar los JWT (usar una clave segura en producción).

## Base de datos

1. Crear una base vacía en PostgreSQL: `psql -U postgres -c "create database gym_api;"`.
2. Apuntar `DATABASE_URL` a esa base.
3. Aplicar las migraciones:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

> Las migraciones están versionadas con **Alembic** y configuradas en `alembic/env.py`, que toma `DATABASE_URL` del `.env`.

## Migraciones (Alembic)

Comandos habituales:

```powershell
# Aplicar todas las migraciones pendientes
.\.venv\Scripts\alembic.exe upgrade head

# Ver la revisión actual de la base
.\.venv\Scripts\alembic.exe current

# Crear una migración a partir de los cambios en los modelos
.\.venv\Scripts\alembic.exe revision --autogenerate -m "descripcion del cambio"

# Revertir la última migración
.\.venv\Scripts\alembic.exe downgrade -1
```

Revisar siempre el archivo generado en `alembic/versions/` antes de aplicarlo.

- La cadena arranca en `0001_postgres` (el esquema completo). Las migraciones de la etapa SQL Server quedaron en
  `alembic/legacy_mssql/` solo como historial: Alembic no las lee.
- Los enums se guardan como texto (`native_enum=False`) con el **NAME** del miembro (`GYM_OWNER`, `PECHO`): agregar
  un valor nuevo no necesita migración, salvo que supere el largo de la columna.
- `scripts/copy_mssql_to_postgres.py` copió los datos de la base vieja de SQL Server (uso único; requiere `pyodbc`).


## Ejecución

Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

La API queda disponible en:

- API: http://127.0.0.1:8000
- Documentación interactiva (Swagger): http://127.0.0.1:8000/docs
- Esquema OpenAPI: http://127.0.0.1:8000/openapi.json

## Roles y permisos (multi-gimnasio)

La plataforma aloja **varios gimnasios**. Cada usuario pertenece a un gimnasio (`gym_id`), salvo el admin de la plataforma.

| Rol | Quién | Alcance |
|---|---|---|
| `admin` | Administrador de la plataforma (sin gimnasio) | Crea, edita y suspende gimnasios; crea y administra las cuentas `gym_owner`. Puede **leer** todo (usuarios, pagos, rutinas, perfiles) y filtrar por `?gym_id=`, pero no opera dentro de un gimnasio (no cobra, no arma rutinas). Edita y borra ejercicios del catálogo global. |
| `gym_owner` | Cuenta de cada gimnasio | Todo dentro de **su** gimnasio: alta de profesores y socios, habilitaciones, roles (`profesor`/`cliente`), perfiles deportivos, pagos y rutinas. |
| `profesor` | Entrenador de un gimnasio | Lee socios y perfiles de su gimnasio; gestiona rutinas y sus ejercicios. |
| `cliente` | Socio | Solo lo propio: `/users/me`, `/sport-profiles/me`, `/routines/me`, `/payment/me`, `/payment/me/status`. |

Reglas transversales:

- Un recurso de **otro gimnasio** responde `404` (no `403`), para no revelar que existe.
- El `gym_id` siempre sale del usuario logueado, nunca del body.
- Usuario dado de baja (`inactivo`) o gimnasio suspendido → `403` en cualquier request, aunque el token siga vigente.
- Email, DNI y teléfono son únicos en todo el sistema: una persona pertenece a un solo gimnasio.
- El catálogo de ejercicios es **global**: cualquier personal puede agregar; editar/borrar solo `admin`.

## Privacidad del admin de plataforma

El `admin` ve los gimnasios, las cuentas `gym_owner`, el catálogo y **cantidades** por gimnasio (`/gyms/stats`).
No ve datos de socios ni profesores, ni sus pagos, rutinas o perfiles: esos datos son de cada gimnasio (en
`services/scope.py`, `same_gym` solo le deja ver roles `admin`/`gym_owner`).

## Prueba gratis y suscripción

- `POST /signup/trial` (público) crea el gimnasio en `plan_status=trial` con `trial_ends_at` = hoy + 30 días, crea su `gym_owner` y devuelve la sesión iniciada (mismos campos que el login + `gym`).
- Estados de `plan_status`: `trial`, `active`, `past_due` (sigue entrando, el front avisa), `cancelled`.
- Prueba vencida o `cancelled` → **402** en cualquier request de ese gimnasio. El `gym_owner` igual puede loguearse, refrescar y ver `GET /users/me` y `GET /gyms/me` para que el front muestre la pantalla de suscripción.
- `GET /gyms/me` y `GET /gyms/{id}` incluyen `plan_status`, `trial_ends_at`, `trial_days_left` y `has_access`.
- Mientras no haya cobro automático, el admin activa a mano: `PATCH /gyms/{id}` con `{"plan_status": "active"}`.
- Los gimnasios creados por el admin (`POST /gyms`) nacen `active`.

```bash
curl -X POST http://127.0.0.1:8000/signup/trial \
  -H "Content-Type: application/json" \
  -d '{"gym": {"name": "Gym Sur", "slug": "gym-sur"},
       "owner": {"email": "duenio@sur.com", "password": "clave1234", "name": "Laura", "lastname": "Sur", "dni": "30111222", "phone": "1130111222"}}'
```

## Autenticación (JWT)

- `POST /auth/login` (form OAuth2) devuelve un **par de tokens**:

```json
{"access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 1800}
```

- `access_token`: se manda en cada request (`Authorization: Bearer ...`). Dura `ACCESS_TOKEN_EXPIRE_MINUTES` (30 por defecto).
- `refresh_token`: dura `REFRESH_TOKEN_EXPIRE_DAYS` (7 por defecto). Solo sirve para `POST /auth/refresh`, que devuelve un par nuevo. No se acepta como access (ni al revés).
- Flujo del front: si una request da `401`, llamar a `/auth/refresh` con el refresh guardado, reintentar con el access nuevo y, si el refresh también da `401`, mandar al login. Así la sesión dura días sin que el access viva más de 30 minutos.
- Login con email inexistente o contraseña mala: mismo `401` (`Email o contraseña incorrectos`).

## Endpoints

### Autenticación

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `POST` | `/auth/register` | Público | Registro de socio en un gimnasio (`gym_slug`). Crea `cliente` en `pendiente_habilitacion`. |
| `POST` | `/auth/login` | Público | Form OAuth2 (`username=<email>`, `password=<clave>`, opcional `remember=true`). Devuelve access + refresh. Con `remember` el refresh dura 30 días (`REFRESH_TOKEN_REMEMBER_DAYS`) y cada refresh lo renueva. |
| `POST` | `/auth/refresh` | Público (refresh token) | Body `{"refresh_token": "..."}`. Devuelve un par nuevo. |
| `PATCH` | `/auth/password` | Autenticado | Cambia la contraseña propia (`old_password` y `new_password`). |
| `POST` | `/auth/forgot-password` | Público | Body `{"email"}`. Manda un link para restablecer (vence en 30 min, sirve una vez). Responde `202` igual exista o no el email. |
| `POST` | `/auth/reset-password` | Público | Body `{"token", "new_password"}` con el token del link. Link vencido o usado → `400`. |

### Gimnasios

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `POST` | `/signup/trial` | Público | Prueba gratis: crea gimnasio + `gym_owner` y devuelve la sesión. |
| `GET` | `/gyms/slug-available?slug=` | Público | `{"slug", "available"}` para validar el slug en vivo. |
| `GET` | `/gyms/public/{slug}` | Público | Nombre del gimnasio, para la pantalla de registro. `404` si no existe o está suspendido. |
| `GET` | `/gyms/stats` | `admin` | Por gimnasio: cantidad de socios (activos y pendientes), profesores y hasta cuándo pagó. Sin datos personales. |
| `GET` | `/gyms/payments` | `admin` | Cobros de la plataforma a los gimnasios (suscripciones): `gym_id`, `desde`, `hasta`, `limit`/`offset` + `X-Total-Count`. |
| `POST` | `/gyms/{id}/payments` | `admin` | Registra un pago de suscripción (`amount`, `payment_method`, `currency` USD): cubre un mes más desde el último vencimiento y deja el gimnasio `active`. |
| `DELETE` | `/gyms/payments/{id}` | `admin` | Borra un cobro mal cargado. |
| `GET` | `/gyms/me` | `gym_owner` | Datos de su gimnasio. |
| `PATCH` | `/gyms/me` | `gym_owner` | Edita nombre, dirección y teléfono (no el slug ni el estado). |
| `POST` | `/gyms` | `admin` | Crea un gimnasio (`name`, `slug`, `address`, `phone`). Slug repetido → `409`. |
| `GET` | `/gyms` | `admin` | Lista los gimnasios. |
| `GET` | `/gyms/{id}` | `admin` | Detalle. |
| `PATCH` | `/gyms/{id}` | `admin` | Edita; `active` suspende/reactiva; `plan_status` y `trial_ends_at` manejan la suscripción. |
| `DELETE` | `/gyms/{id}` | `admin` | Baja lógica (suspende el gimnasio y bloquea a sus usuarios). |
| `POST` | `/gyms/{id}/owner` | `admin` | Crea la cuenta `gym_owner` del gimnasio. |

### Usuarios

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/users/me` | Autenticado | Datos del usuario logueado (incluye `gym_id`). |
| `PATCH` | `/users/me` | Autenticado | Edita los propios datos (`email`, `name`, `lastname`, `dni`, `phone`). |
| `POST` | `/users` | `gym_owner` | Alta de `profesor` (habilitado) o `cliente` (pendiente) en su gimnasio. |
| `GET` | `/users/import/template` | `gym_owner` | Planilla modelo (.xlsx) para importar socios. |
| `POST` | `/users/import` | `gym_owner` | Multipart `file` (.xlsx o .csv, hasta 300 filas). Columnas Nombre, Apellido, DNI, Email (+ Teléfono, Monto cuota, Vence, con sinónimos). Crea socios habilitados con contraseña inicial `Gym` + DNI y, con monto y vencimiento, su pago. Devuelve `created`, `payments` y `skipped` (fila y motivo). |
| `GET` | `/users` | `profesor` / `gym_owner` / `admin` | Usuarios del gimnasio propio. El admin ve todos o `?gym_id=`. Filtros `rol`, `state`, `q` (nombre, email o DNI); `limit`/`offset` paginan y el header `X-Total-Count` trae el total. |
| `GET` | `/users/{id}` | `profesor` / `gym_owner` / `admin` | Detalle (otro gimnasio → `404`). |
| `PATCH` | `/users/{id}` | `gym_owner` / `admin` | `gym_owner`: profesores y clientes de su gimnasio. `admin`: cuentas `gym_owner`. |
| `PATCH` | `/users/{id}/habilitar` | `gym_owner` / `admin` | Habilita (o reactiva) al usuario. |
| `PATCH` | `/users/{id}/password` | `gym_owner` / `admin` | Body `{"new_password"}`: clave nueva para quien la olvidó. El admin, a cuentas `gym_owner`; el dueño, a sus socios y profesores. |
| `PATCH` | `/users/{id}/rol` | `gym_owner` | Solo `profesor` ↔ `cliente`. No permite cambiar el propio rol. |
| `DELETE` | `/users/{id}` | `gym_owner` / `admin` | Baja lógica (`inactivo`); conserva su historial. |

### Perfiles deportivos

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/sport-profiles/me` | Autenticado | Perfiles del usuario logueado. |
| `GET` | `/sport-profiles` | `profesor` / `gym_owner` / `admin` | Perfiles del gimnasio (admin: todos o `?gym_id=`). |
| `GET` | `/sport-profiles/{id}` | `profesor` / `gym_owner` / `admin` | Detalle. |
| `POST` | `/sport-profiles` | `gym_owner` | Crea un perfil para un socio habilitado de su gimnasio. |
| `PATCH` | `/sport-profiles/{id}` | `gym_owner` | Actualiza un perfil. |
| `DELETE` | `/sport-profiles/{id}` | `gym_owner` | Elimina un perfil. |

### Ejercicios (catálogo global)

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/exercises` | Autenticado | Lista ejercicios. Filtro opcional `?muscular_group=pecho`. |
| `GET` | `/exercises/{id}` | Autenticado | Detalle de un ejercicio. |
| `POST` | `/exercises` | `profesor` / `gym_owner` / `admin` | Crea un ejercicio. Devuelve `409` si el nombre ya existe. |
| `PATCH` | `/exercises/{id}` | `admin` | Actualiza un ejercicio (afecta a todos los gimnasios). |
| `DELETE` | `/exercises/{id}` | `admin` | Elimina un ejercicio. |
| `PUT` | `/exercises/{id}/image` | `admin` | Sube o reemplaza la imagen (multipart, campo `file`; JPG/PNG/WEBP/GIF hasta 2 MB, validado por contenido). Se sirve en `/media/...`. |
| `DELETE` | `/exercises/{id}/image` | `admin` | Quita la imagen (borra el archivo). |

Cada ejercicio tiene `primary_muscles` y `secondary_muscles` (listas de `pecho`, `hombros`, `biceps`, `triceps`, `antebrazos`, `abdominales`, `dorsales`, `espalda_media`, `trapecios`, `lumbares`, `cuello`, `gluteos`, `cuadriceps`, `isquiotibiales`, `gemelos`, `aductores`, `abductores`) para el mapa muscular del front, más `image_url` (URL externa o `/media/...` subida) y `video_url` (link de YouTube; se acepta `watch`, `youtu.be`, `shorts` o `embed` y se guarda normalizado). Los archivos se guardan en `MEDIA_ROOT` (default `media/`, ignorado por git).

Grupos musculares válidos: `pecho`, `espalda`, `pierna`, `hombro`, `biceps`, `triceps`, `abdomen`, `gluteo`, `full_body`.

### Rutinas

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/routines/me` | Autenticado | Rutinas del usuario logueado (con sus ejercicios). |
| `GET` | `/routines` | `profesor` / `gym_owner` / `admin` | Rutinas del gimnasio (admin: todas o `?gym_id=`). |
| `GET` | `/routines/{id}` | Dueño o personal del gimnasio | Detalle de una rutina con sus ejercicios. |
| `POST` | `/routines` | `profesor` / `gym_owner` | Crea una rutina para un socio de su gimnasio. |
| `GET` | `/routines/templates` | `profesor` / `gym_owner` | Plantillas del gimnasio (primero, `id` "gym-<n>", con `editable` y `author`) y las de GymSystem (`services/routine_templates.py`: full body, torso/pierna, empuje/tirón/piernas, glúteos, hipertrofia). |
| `POST` | `/routines/templates` | `profesor` / `gym_owner` | Plantilla propia del gimnasio: `name`, `level`, `description` y `exercises` (`exercise_id`, `day`, `sets`, `repetitions`, `rest`). |
| `POST` | `/routines/templates/from-routine` | `profesor` / `gym_owner` | "Guardar como plantilla": `{routine_id, name}` copia los ejercicios de una rutina del gimnasio. |
| `GET` / `PATCH` / `DELETE` | `/routines/templates/{id}` | `profesor` / `gym_owner` | Una plantilla del gimnasio. Editar y borrar: el dueño cualquiera, el profesor solo las suyas (`403`). `exercises` en el PATCH reemplaza la lista. |
| `POST` | `/routines/from-template` | `profesor` / `gym_owner` | Body `{user_id, template_id, date_generated}` (`template_id` de GymSystem o "gym-<n>"): crea la rutina con todos los ejercicios de la plantilla (los que no estén en el catálogo se saltean). |
| `PATCH` | `/routines/{id}` | `profesor` / `gym_owner` | Actualiza fecha o estado de la rutina. |
| `DELETE` | `/routines/{id}` | `profesor` / `gym_owner` | Elimina una rutina y sus ejercicios. |

#### Ejercicios de una rutina

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/routines/{routine_id}/exercises` | Dueño o personal del gimnasio | Lista los ejercicios de la rutina. |
| `POST` | `/routines/{routine_id}/exercises` | `profesor` / `gym_owner` | Agrega un ejercicio a la rutina. |
| `PATCH` | `/routines/{routine_id}/exercises/{id}` | `profesor` / `gym_owner` | Actualiza series, repeticiones, descanso, día u orden. |
| `DELETE` | `/routines/{routine_id}/exercises/{id}` | `profesor` / `gym_owner` | Quita un ejercicio de la rutina. |

Campos de un ejercicio de rutina:

```json
{
  "exercise_id": 1,
  "day": "lunes",
  "sets": 4,
  "repetitions": "8-12",
  "position": 1,
  "rest": 90
}
```

- `day`: día de la semana (`lunes` … `domingo`, minúscula y sin acento).
- `sets`: cantidad de series.
- `repetitions`: repeticiones (texto, admite rangos como `"8-12"`).
- `position`: orden dentro del día.
- `rest`: descanso en segundos.

### Pagos

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| `GET` | `/payment/me` | Autenticado | Historial de pagos del usuario logueado. |
| `GET` | `/payment/me/status` | Autenticado | Estado de la membresía propia (`vigente`, `expiration_date`, `dias_restantes`). |
| `GET` | `/payment/{user_id}/status` | `gym_owner` / `admin` | Estado de la membresía de un socio. |
| `GET` | `/payment` | `gym_owner` / `admin` | Pagos del gimnasio (admin: todos o `?gym_id=`), más nuevos primero. Filtros `desde`/`hasta` (fecha de pago, `YYYY-MM-DD`) y `user_id`; `limit`/`offset` + `X-Total-Count`. |
| `GET` | `/payment/{id}` | `gym_owner` / `admin` | Detalle de un pago. |
| `POST` | `/payment` | `gym_owner` | Registra un pago para un socio de su gimnasio. |
| `DELETE` | `/payment/{id}` | `gym_owner` | Elimina un pago. |

Métodos de pago válidos: `tarjeta`, `efectivo`, `transferencia`, `mercado_pago`.

Los importes se guardan como `NUMERIC(10, 2)` y se devuelven en el JSON como string decimal (por ejemplo `"1500.50"`) para evitar errores de redondeo.

## Ejemplos de uso

### Registro (en el gimnasio `centro`)

```bash
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "socio@example.com",
    "password": "clave1234",
    "name": "Juan",
    "lastname": "Pérez",
    "dni": "12345678",
    "phone": "1123456789",
    "gym_slug": "centro"
  }'
```

### Login y refresh

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=socio@example.com&password=clave1234"

curl -X POST http://127.0.0.1:8000/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh-token>"}'
```

### Alta de un gimnasio y su dueño (admin)

```bash
curl -X POST http://127.0.0.1:8000/gyms \
  -H "Authorization: Bearer <token-admin>" \
  -H "Content-Type: application/json" \
  -d '{"name": "Gym Sur", "slug": "sur"}'

curl -X POST http://127.0.0.1:8000/gyms/4/owner \
  -H "Authorization: Bearer <token-admin>" \
  -H "Content-Type: application/json" \
  -d '{"email": "duenio@sur.com", "password": "clave1234", "name": "Laura", "lastname": "Sur", "dni": "30111222", "phone": "1130111222"}'
```

### Crear una rutina y agregarle un ejercicio (profesor)

```bash
curl -X POST http://127.0.0.1:8000/routines \
  -H "Authorization: Bearer <token-profesor>" \
  -H "Content-Type: application/json" \
  -d '{"user_id": 5, "date_generated": "2026-10-23", "state": true}'
```

```bash
curl -X POST http://127.0.0.1:8000/routines/1/exercises \
  -H "Authorization: Bearer <token-profesor>" \
  -H "Content-Type: application/json" \
  -d '{"exercise_id": 1, "day": "lunes", "sets": 4, "repetitions": "8-12", "position": 1, "rest": 90}'
```

## Admin de plataforma y datos de demo

El registro crea siempre usuarios `cliente`. El admin de la plataforma se crea con un script idempotente:

```powershell
.\.venv\Scripts\python.exe seed_admin.py
```

Crea `admin@gymsass.com` con contraseña `Admin1234!` (cambiala con `PATCH /auth/password`). Se puede personalizar con variables de entorno: `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`, `ADMIN_LASTNAME`, `ADMIN_DNI`, `ADMIN_PHONE`. Si ya existe un usuario con ese email, DNI o teléfono, no crea nada.

Para probar el multi-gimnasio hay datos de demo (dos gimnasios, `centro` y `norte`, cada uno con `gym_owner`, profesor y cliente; contraseña `Demo1234!`):

```powershell
.\.venv\Scripts\python.exe seed_demo.py
```

La migración `a1c4e7b9d2f0` crea el gimnasio `principal` y le asigna los usuarios que ya existían (todos menos los `ADMIN`). Ese gimnasio no tiene `gym_owner`: crearlo con `POST /gyms/1/owner`.

## Imágenes y músculos del catálogo

```powershell
.\.venv\Scripts\python.exe seed_exercise_muscles.py   # músculos (free-exercise-db, dominio público)
.\.venv\Scripts\python.exe seed_exercise_images.py    # fotos (free-exercise-db: SOLO para pruebas)
```

Ambos son idempotentes y no pisan lo cargado a mano. Las fotos de free-exercise-db no son de dominio público: reemplazarlas antes de publicar el sistema.

## Carga inicial de ejercicios

El script `seed_exercises.py` carga un catálogo inicial de ejercicios (47 ejercicios en los 9 grupos musculares). Es **idempotente**: si se ejecuta varias veces, no duplica los existentes.

```powershell
.\.venv\Scripts\python.exe seed_exercises.py
```

Salida esperada:

```
Ejercicios creados: 47 | saltados (ya existían): 0
```

## Tests

Los tests usan `TestClient` con una base **SQLite en memoria**, así que no necesitan PostgreSQL ni un `.env` válido: `tests/conftest.py` configura las variables de entorno y crea las tablas antes de cada test.

```powershell
# Toda la suite
.\.venv\Scripts\python.exe -m pytest -q

# Un módulo
.\.venv\Scripts\python.exe -m pytest tests/test_auth_controller.py -q
```

Cubren autenticación, usuarios y permisos, ejercicios, perfiles deportivos y ejercicios de rutina. Cada test arranca con la base limpia y datos iniciales (admin, profesor, cliente y un ejercicio).

## Estructura del proyecto

```
GymApi/
├── controllers/      # Routers de FastAPI (capa HTTP)
├── services/         # Lógica de negocio y validaciones
├── repositories/     # Acceso a datos (SQLAlchemy)
├── models/           # Modelos ORM
├── schemas/          # Schemas Pydantic (entrada/salida)
├── security/         # JWT y permisos por rol
├── tests/            # Suite de tests con pytest
├── alembic/          # Migraciones de esquema
├── db.py             # Conexión, sesión e init_db()
├── main.py           # Aplicación FastAPI y registro de routers
├── seed_admin.py     # Carga inicial del primer administrador
├── seed_exercises.py # Carga inicial de ejercicios
├── requirements.txt
└── .env.example
```

Arquitectura en capas: `controllers → services → repositories → models`. Los schemas se usan en services y controllers; los repositories solo trabajan con entidades ORM.

## Deploy (Render + Neon)

La API corre en Docker (`Dockerfile`) y `render.yaml` describe el servicio.

1. **Base (Neon, gratis y sin tarjeta):** en neon.tech, *Sign up* con GitHub → *New project* (PostgreSQL 17,
   región AWS São Paulo o la más cercana). En *Connection details* copiar la cadena y cambiarle el prefijo
   `postgresql://` por `postgresql+psycopg://`:
   `postgresql+psycopg://<usuario>:<clave>@<host>-pooler.<región>.aws.neon.tech/neondb?sslmode=require`
   Usar el host **`-pooler`** (Connection pooling activado en Neon): `db.py` le desactiva los prepared statements a
   psycopg y fuerza `sslmode=require` si falta.
   La base gratis se suspende sin uso y se despierta sola en el primer request (tarda un segundo).
2. **Render:** New → Blueprint → este repo. Cargar `DATABASE_URL`, `ALLOWED_ORIGINS` y `FRONTEND_URL` (la URL de
   Netlify; sin `ALLOWED_ORIGINS` solo se aceptan orígenes de localhost y `"*"` hace fallar el arranque) y, para los mails, `SMTP_*` y `MAIL_FROM`. `SECRET_KEY` la genera Render. Cada deploy corre
   `alembic upgrade head` antes de levantar la API. El health check de Render es `GET /health` (no toca la base).
3. **Datos iniciales:** desde tu máquina, con `DATABASE_URL` apuntando a Neon (y `alembic upgrade head` hecho): `python seed_admin.py` (admin) y
   `python seed_exercises.py` + `python seed_exercise_muscles.py` (catálogo). No correr los seeds de demo en producción.
4. **Mails:** Resend (gratis hasta 3.000 por mes) con un dominio verificado: `RESEND_API_KEY=re_...` y
   `MAIL_FROM="GymSystem <no-reply@tu-dominio>"`. Se envían por la API HTTPS de Resend porque Render gratis bloquea
   los puertos SMTP. Sin `RESEND_API_KEY` el link se escribe en el log.

Limitaciones del plan gratis de Render: el servicio se duerme a los 15 minutos sin uso (la primera visita tarda ~50 s)
y el disco se borra en cada deploy, así que las imágenes subidas a ejercicios (`/media`) se pierden: para eso hace
falta un almacenamiento externo (`services/media_storage.py` es el único lugar a cambiar).

## Notas técnicas

- **Enums**: SQLAlchemy guarda los enums por *nombre* (`ADMIN`, `PENDIENTE_HABILITACION`, `PECHO`), mientras que la API los expone por *valor* en minúscula (`admin`, `pendiente_habilitacion`, `pecho`). En SQL manual hay que usar los nombres en mayúscula.
- **`user` es palabra reservada**: en SQL crudo debe citarse como `[user]`.
- **Baja de usuarios**: `DELETE /users/{id}` no elimina el registro; lo pasa a `inactivo` para conservar pagos y rutinas. Se puede reactivar con `PATCH /users/{id}/habilitar`.
- **Sin migraciones manuales**: los cambios de esquema se versionan con Alembic (`alembic/versions/`). `create_all` solo crea tablas faltantes; para bases existentes usar `alembic stamp head`.
- **CORS**: habilitado para todos los orígenes (configuración de desarrollo).
- **Tests**: `pytest` sobre SQLite en memoria (ver [Tests](#tests)); no requieren PostgreSQL.
