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

# Render define $PORT. Primero las migraciones (Alembic) y después la API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
