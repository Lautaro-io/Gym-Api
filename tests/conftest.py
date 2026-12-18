import os

# Configurar variables de entorno de prueba antes de importar la app.
# Asignacion directa (no setdefault): si el shell ya tiene DATABASE_URL
# apuntando a SQL Server, drop_all borraria la base real.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "clave-secreta-de-prueba-isft-194-testing-2026"
os.environ["ALGORITHM"] = "HS256"
# Imágenes subidas en una carpeta temporal, no en media/ del proyecto.
import tempfile
os.environ["MEDIA_ROOT"] = tempfile.mkdtemp(prefix="gymapi-media-")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import db as db_module
from models import Exercise, Gym, SportProfile, User
from models.enums import GrupoMuscularEnum, RolEnum, UserStateEnum

# Engine SQLite en memoria compartido para TestClient
TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

# Se pisan antes de importar main, que ejecuta init_db() al importarse
db_module.engine = TEST_ENGINE
db_module.SessionLocal = TestingSessionLocal

from main import app
from security.jwt_service import create_access_token

# Gimnasio principal (donde ocurre casi todo) y un segundo gimnasio para probar aislamiento.
GYM_ID = 1
OTHER_GYM_ID = 2

OWNER_ID = 1           # gym_owner del gimnasio principal (el cliente por defecto de los tests)
PROFESOR_ID = 2
CLIENTE_ID = 3
ADMIN_ID = 4           # admin de la plataforma (sin gimnasio)
OTHER_OWNER_ID = 5     # gym_owner del otro gimnasio
OTHER_CLIENTE_ID = 6   # cliente del otro gimnasio


def override_get_db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


app.dependency_overrides[db_module.get_db] = override_get_db


def _auth_headers(user_id: int) -> dict[str, str]:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Cada test arranca sin intentos acumulados (el limitador vive en memoria)."""
    from security.rate_limit import limiter
    limiter.reset()


@pytest.fixture(autouse=True)
def setup_database():
    """Reinicia las tablas antes de cada test y carga datos iniciales."""
    db_module.Base.metadata.drop_all(bind=TEST_ENGINE)
    db_module.Base.metadata.create_all(bind=TEST_ENGINE)

    session = TestingSessionLocal()
    try:
        gym = Gym(id=GYM_ID, name="Gimnasio principal", slug="principal", active=True)
        other_gym = Gym(id=OTHER_GYM_ID, name="Otro gimnasio", slug="otro", active=True)
        session.add_all([gym, other_gym])
        session.flush()

        owner = User(
            id=OWNER_ID,
            dni="11111111",
            name="Duenio",
            lastname="Gimnasio",
            phone="1100000001",
            email="owner@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.GYM_OWNER,
            state=UserStateEnum.ACTIVO,
            gym_id=GYM_ID,
        )
        platform_admin = User(
            id=ADMIN_ID,
            dni="44444440",
            name="Admin",
            lastname="Plataforma",
            phone="1100000040",
            email="admin@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.ADMIN,
            state=UserStateEnum.ACTIVO,
            gym_id=None,
        )
        other_owner = User(
            id=OTHER_OWNER_ID,
            dni="55555550",
            name="Otro",
            lastname="Duenio",
            phone="1100000050",
            email="otro.owner@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.GYM_OWNER,
            state=UserStateEnum.ACTIVO,
            gym_id=OTHER_GYM_ID,
        )
        other_cliente = User(
            id=OTHER_CLIENTE_ID,
            dni="66666660",
            name="Ana",
            lastname="Lopez",
            phone="1100000060",
            email="otro.cliente@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.CLIENTE,
            state=UserStateEnum.HABILITADO_ENTRENAR,
            gym_id=OTHER_GYM_ID,
        )
        profesor = User(
            id=PROFESOR_ID,
            dni="22222222",
            name="Profe",
            lastname="Entrenador",
            phone="1100000002",
            email="profe@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.PROFESOR,
            state=UserStateEnum.ACTIVO,
            gym_id=GYM_ID,
        )
        cliente = User(
            id=CLIENTE_ID,
            dni="33333333",
            name="Juan",
            lastname="Perez",
            phone="1100000003",
            email="cliente@gymsass.com",
            hashed_password="hashed_password",
            rol=RolEnum.CLIENTE,
            state=UserStateEnum.HABILITADO_ENTRENAR,
            gym_id=GYM_ID,
        )
        ejercicio_inicial = Exercise(
            id=1,
            name="Press de banca",
            description="Press plano con barra olímpica",
            muscular_group=GrupoMuscularEnum.PECHO,
        )
        perfil_inicial = SportProfile(
            id=1,
            user_id=OWNER_ID,
            goal="Hipertrofia muscular",
            level="Intermedio",
            days_per_week=4,
            session_duration=60,
            age=25,
            injuries="Ninguna",
            trainer_tracking=True,
        )
        perfil_profesor = SportProfile(
            id=2,
            user_id=PROFESOR_ID,
            goal="Fuerza",
            level="Avanzado",
            days_per_week=5,
            session_duration=75,
            age=35,
            injuries="Ninguna",
            trainer_tracking=True,
        )
        perfil_cliente = SportProfile(
            id=3,
            user_id=CLIENTE_ID,
            goal="Definición muscular",
            level="Principiante",
            days_per_week=3,
            session_duration=45,
            age=28,
            injuries="Ninguna",
            trainer_tracking=False,
        )
        perfil_otro_cliente = SportProfile(
            id=4,
            user_id=OTHER_CLIENTE_ID,
            goal="Resistencia",
            level="Principiante",
            days_per_week=2,
            session_duration=40,
            age=30,
            injuries=None,
            trainer_tracking=False,
        )
        session.add_all([
            owner, profesor, cliente, platform_admin, other_owner, other_cliente,
            ejercicio_inicial, perfil_inicial, perfil_profesor, perfil_cliente, perfil_otro_cliente,
        ])
        session.commit()
        yield
    finally:
        session.close()


@pytest.fixture
def client():
    """TestClient con token del GYM_OWNER del gimnasio principal por defecto.

    Para probar otro rol o la falta de token, pasar headers explicitos:
    client.get("/users", headers=auth_cliente) / headers={"Authorization": "Bearer malo"}
    """
    with TestClient(app, headers=_auth_headers(OWNER_ID)) as test_client:
        yield test_client


@pytest.fixture
def auth_owner():
    return _auth_headers(OWNER_ID)


@pytest.fixture
def auth_admin():
    """Admin de la plataforma (sin gimnasio)."""
    return _auth_headers(ADMIN_ID)


@pytest.fixture
def auth_other_owner():
    return _auth_headers(OTHER_OWNER_ID)


@pytest.fixture
def auth_other_cliente():
    return _auth_headers(OTHER_CLIENTE_ID)


@pytest.fixture
def auth_profesor():
    return _auth_headers(PROFESOR_ID)


@pytest.fixture
def auth_cliente():
    return _auth_headers(CLIENTE_ID)
