import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("No DATABASE_URL set in environment")


def _engine_options(url: str) -> dict:
    """Opciones del pool según la base. SQLite (tests) usa las de SQLAlchemy por defecto."""
    if not url.startswith("postgresql"):
        return {}
    connect_args = {}
    # Neon exige TLS: si la URL no trae sslmode, se fuerza.
    if "neon.tech" in url and "sslmode=" not in url:
        connect_args["sslmode"] = "require"
    # El host "-pooler" de Neon pasa por PgBouncer (modo transacción): sin prepared statements de psycopg.
    if "-pooler" in url:
        connect_args["prepare_threshold"] = None
    return {
        # pre_ping: Neon suspende la base sin uso y corta conexiones ociosas; recycle las renueva cada 5 min.
        "pool_pre_ping": True,
        "pool_recycle": 300,
        # Render free es una sola instancia chica: pocas conexiones alcanzan y no agotan el límite de Neon.
        "pool_size": 5,
        "max_overflow": 5,
        "pool_timeout": 30,
        "connect_args": connect_args,
    }


engine = create_engine(DATABASE_URL, echo=False, **_engine_options(DATABASE_URL))

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
