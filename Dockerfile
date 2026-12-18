# Imagen de la API para Render (o cualquier host con Docker). Base PostgreSQL (Neon): psycopg trae
# su propio libpq en el wheel binario, así que no hace falta instalar nada del sistema.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# La API corre sin privilegios de root; solo puede escribir en /app (media/ incluida).
RUN useradd --create-home --uid 10001 app && mkdir -p /app/media && chown -R app:app /app
USER app

# Render define $PORT. Primero las migraciones (Alembic) y después la API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
