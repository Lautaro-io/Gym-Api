"""Carga dos gimnasios de demo con su gym_owner, un profesor y un cliente cada uno.

Uso (desde la raíz del proyecto, después de `alembic upgrade head` y `seed_admin.py`):

    .\\.venv\\Scripts\\python.exe seed_demo.py

Idempotente: si el gimnasio (por slug) o el usuario (por email) ya existen, los saltea.
Contraseña de todos los usuarios de demo: Demo1234!
"""

from db import SessionLocal, init_db
from models import Gym, User
from models.enums import RolEnum, UserStateEnum
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from services.password_service import hash_password

DEMO_PASSWORD = "Demo1234!"

GYMS = [
    {
        "gym": {"name": "Gym Centro", "slug": "centro", "address": "Av. Principal 100", "phone": "1140000001"},
        "users": [
            ("owner.centro@demo.com", "Olga", "Centro", "20000001", "1150000001", RolEnum.GYM_OWNER, UserStateEnum.ACTIVO),
            ("profe.centro@demo.com", "Pablo", "Centro", "20000002", "1150000002", RolEnum.PROFESOR, UserStateEnum.HABILITADO_ENTRENAR),
            ("socio.centro@demo.com", "Sofia", "Centro", "20000003", "1150000003", RolEnum.CLIENTE, UserStateEnum.HABILITADO_ENTRENAR),
        ],
    },
    {
        "gym": {"name": "Gym Norte", "slug": "norte", "address": "Calle Norte 200", "phone": "1140000002"},
        "users": [
            ("owner.norte@demo.com", "Omar", "Norte", "20000011", "1150000011", RolEnum.GYM_OWNER, UserStateEnum.ACTIVO),
            ("profe.norte@demo.com", "Paula", "Norte", "20000012", "1150000012", RolEnum.PROFESOR, UserStateEnum.HABILITADO_ENTRENAR),
            ("socio.norte@demo.com", "Santiago", "Norte", "20000013", "1150000013", RolEnum.CLIENTE, UserStateEnum.PENDIENTE_HABILITACION),
        ],
    },
]


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        gyms = GymRepository(db)
        users = UserRepository(db)
        for item in GYMS:
            gym = gyms.get_by_slug(item["gym"]["slug"])
            if gym:
                print(f"Gimnasio '{gym.slug}' ya existe (salteado)")
            else:
                gym = gyms.create(Gym(**item["gym"], active=True))
                print(f"Gimnasio creado: {gym.name} (slug '{gym.slug}', id {gym.id})")

            for email, name, lastname, dni, phone, rol, state in item["users"]:
                if users.get_by_email(email) or users.get_by_dni(dni) or users.get_by_phone(phone):
                    print(f"  {email} ya existe (salteado)")
                    continue
                users.create(User(
                    email=email, name=name, lastname=lastname, dni=dni, phone=phone,
                    hashed_password=hash_password(DEMO_PASSWORD), rol=rol, state=state, gym_id=gym.id,
                ))
                print(f"  {rol.value:<9} {email}")
        print(f"Contraseña de los usuarios de demo: {DEMO_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
