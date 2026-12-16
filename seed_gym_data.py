"""Carga datos de prueba realistas en UN gimnasio existente.

Uso (desde la raíz del proyecto):

    .\\.venv\\Scripts\\python.exe seed_gym_data.py --owner-email dueño@ejemplo.com
    .\\.venv\\Scripts\\python.exe seed_gym_data.py --slug lar-gym

Crea en ese gimnasio:
- 2 profesores y 24 socios (habilitados, pendientes y algún dado de baja);
- perfil deportivo para los socios habilitados;
- pagos de los últimos 6 meses (con socios al día, por vencer y vencidos);
- rutinas semanales con ejercicios del catálogo para la mayoría de los socios con perfil.

Idempotente: los usuarios se reconocen por email (`<algo>.<slug>@demo.com`); si ya existen
no se duplican ni se les vuelven a cargar pagos/perfiles/rutinas.
Contraseña de todos los usuarios creados: Demo1234!
Requiere el catálogo de ejercicios (seed_exercises.py).
"""
import argparse
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from db import SessionLocal
from models import Exercise, Gym, Payment, Routine, RoutineExercise, SportProfile, User
from models.enums import DiaSemanaEnum, GrupoMuscularEnum, MetodoPagoEnum, RolEnum, UserStateEnum
from services.password_service import hash_password

DEMO_PASSWORD = "Demo1234!"
CUOTA = Decimal("25000.00")

PROFESORES = [("Martín", "Suárez"), ("Carla", "Benítez")]
SOCIOS = [
    ("Sofía", "Martínez"), ("Juan", "Pérez"), ("Lucía", "Rodríguez"), ("Mateo", "González"),
    ("Valentina", "López"), ("Santiago", "García"), ("Camila", "Fernández"), ("Benjamín", "Sánchez"),
    ("Martina", "Romero"), ("Thiago", "Díaz"), ("Emilia", "Álvarez"), ("Joaquín", "Torres"),
    ("Isabella", "Ruiz"), ("Lautaro", "Ramírez"), ("Julieta", "Flores"), ("Tomás", "Acosta"),
    ("Mía", "Medina"), ("Facundo", "Herrera"), ("Abril", "Aguirre"), ("Nicolás", "Molina"),
    ("Catalina", "Castro"), ("Ignacio", "Ortiz"), ("Agustina", "Silva"), ("Bruno", "Rojas"),
]
OBJETIVOS = ["Hipertrofia", "Bajar de peso", "Fuerza", "Resistencia", "Tonificación", "Salud general"]
NIVELES = ["Principiante", "Intermedio", "Avanzado"]
LESIONES = [None, None, None, None, "Rodilla derecha", "Lumbalgia leve", "Hombro izquierdo"]

# Días de entrenamiento según días por semana, y grupos musculares por día.
DIAS_POR_FRECUENCIA = {
    2: [DiaSemanaEnum.LUNES, DiaSemanaEnum.JUEVES],
    3: [DiaSemanaEnum.LUNES, DiaSemanaEnum.MIERCOLES, DiaSemanaEnum.VIERNES],
    4: [DiaSemanaEnum.LUNES, DiaSemanaEnum.MARTES, DiaSemanaEnum.JUEVES, DiaSemanaEnum.VIERNES],
    5: [DiaSemanaEnum.LUNES, DiaSemanaEnum.MARTES, DiaSemanaEnum.MIERCOLES, DiaSemanaEnum.JUEVES, DiaSemanaEnum.VIERNES],
}
SPLIT = [
    [GrupoMuscularEnum.PECHO, GrupoMuscularEnum.TRICEPS, GrupoMuscularEnum.ABDOMEN],
    [GrupoMuscularEnum.ESPALDA, GrupoMuscularEnum.BICEPS],
    [GrupoMuscularEnum.PIERNA, GrupoMuscularEnum.GLUTEO],
    [GrupoMuscularEnum.HOMBRO, GrupoMuscularEnum.ABDOMEN],
    [GrupoMuscularEnum.FULL_BODY, GrupoMuscularEnum.PIERNA],
]


def find_gym(db, slug: str | None, owner_email: str | None) -> Gym:
    if owner_email:
        owner = db.query(User).filter(User.email == owner_email).first()
        if not owner or owner.gym_id is None:
            raise SystemExit(f"No hay un usuario con gimnasio para {owner_email}")
        return db.get(Gym, owner.gym_id)
    gym = db.query(Gym).filter(Gym.slug == slug).first()
    if not gym:
        raise SystemExit(f"No existe el gimnasio con slug '{slug}'")
    return gym


def get_or_create_user(db, gym: Gym, idx: int, name: str, lastname: str, rol: RolEnum,
                       state: UserStateEnum) -> tuple[User, bool]:
    tag = "profe" if rol == RolEnum.PROFESOR else "socio"
    email = f"{tag}{idx:02d}.{gym.slug}@demo.com"
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        return existing, False
    # DNI y teléfono deterministas por gimnasio, para no chocar con otros datos.
    offset = 0 if rol == RolEnum.PROFESOR else 100
    user = User(
        email=email, name=name, lastname=lastname,
        dni=f"4{gym.id:02d}{offset + idx:05d}"[:8],
        phone=f"119{gym.id:02d}{offset + idx:05d}",
        hashed_password=hash_password(DEMO_PASSWORD), rol=rol, state=state, gym_id=gym.id,
    )
    db.add(user)
    db.flush()
    return user, True


def add_payments(db, user: User, rng: random.Random, now: datetime, situacion: str) -> int:
    """Cuotas mensuales hacia atrás. situacion: al_dia | por_vencer | vencido."""
    meses = rng.randint(2, 6)
    # Cuánto falta para el vencimiento de la última cuota.
    ultimo_vto = {
        "al_dia": now + timedelta(days=rng.randint(10, 28)),
        "por_vencer": now + timedelta(days=rng.randint(1, 6)),
        "vencido": now - timedelta(days=rng.randint(3, 25)),
    }[situacion]
    count = 0
    for m in range(meses):
        vto = ultimo_vto - timedelta(days=30 * m)
        pago = vto - timedelta(days=30) + timedelta(hours=rng.randint(9, 20))
        db.add(Payment(
            user_id=user.id,
            amount=CUOTA if m < 3 else CUOTA - Decimal("3000.00"),
            payment_method=rng.choice(list(MetodoPagoEnum)),
            payment_date=pago,
            expiration_date=vto.replace(hour=23, minute=59, second=59),
        ))
        count += 1
    return count


def add_routine(db, user: User, profile: SportProfile, by_group: dict, rng: random.Random) -> int:
    dias = DIAS_POR_FRECUENCIA.get(profile.days_per_week, DIAS_POR_FRECUENCIA[3])
    routine = Routine(user_id=user.id, date_generated=date.today() - timedelta(days=rng.randint(0, 40)), state=True)
    db.add(routine)
    db.flush()
    total = 0
    for i, dia in enumerate(dias):
        grupos = SPLIT[i % len(SPLIT)]
        elegidos: list[Exercise] = []
        for grupo in grupos:
            opciones = [e for e in by_group.get(grupo, []) if e not in elegidos]
            elegidos += rng.sample(opciones, k=min(2, len(opciones)))
        for pos, ex in enumerate(elegidos[:5], start=1):
            db.add(RoutineExercise(
                routine_id=routine.id, exercise_id=ex.id, day=dia.value,
                sets=rng.choice([3, 4, 4, 5]), repetitions=rng.choice(["8-10", "10-12", "12", "15", "6-8"]),
                position=pos, rest=rng.choice([60, 75, 90, 120]),
            ))
            total += 1
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--slug")
    target.add_argument("--owner-email")
    args = parser.parse_args()

    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        gym = find_gym(db, args.slug, args.owner_email)
        exercises = db.query(Exercise).all()
        if not exercises:
            raise SystemExit("El catálogo de ejercicios está vacío: corré seed_exercises.py primero.")
        by_group: dict = {}
        for ex in exercises:
            by_group.setdefault(ex.muscular_group, []).append(ex)

        stats = {"profesores": 0, "socios": 0, "perfiles": 0, "pagos": 0, "rutinas": 0, "ejercicios": 0}

        for i, (name, lastname) in enumerate(PROFESORES, start=1):
            _, created = get_or_create_user(db, gym, i, name, lastname, RolEnum.PROFESOR, UserStateEnum.HABILITADO_ENTRENAR)
            stats["profesores"] += created

        for i, (name, lastname) in enumerate(SOCIOS, start=1):
            # Mezcla de estados: la mayoría habilitados, algunos pendientes y uno dado de baja.
            if i in (5, 13, 21):
                state = UserStateEnum.PENDIENTE_HABILITACION
            elif i == 24:
                state = UserStateEnum.INACTIVO
            else:
                state = UserStateEnum.HABILITADO_ENTRENAR
            socio, created = get_or_create_user(db, gym, i, name, lastname, RolEnum.CLIENTE, state)
            if not created:
                continue
            stats["socios"] += 1

            if state == UserStateEnum.PENDIENTE_HABILITACION:
                continue  # todavía no entregó la ficha: sin pagos ni perfil

            situacion = "vencido" if state == UserStateEnum.INACTIVO or i % 7 == 0 else (
                "por_vencer" if i % 5 == 0 else "al_dia")
            stats["pagos"] += add_payments(db, socio, rng, now, situacion)

            if state != UserStateEnum.HABILITADO_ENTRENAR:
                continue
            profile = SportProfile(
                user_id=socio.id, goal=rng.choice(OBJETIVOS), level=rng.choice(NIVELES),
                days_per_week=rng.choice([2, 3, 3, 4, 4, 5]), session_duration=rng.choice([45, 60, 60, 75, 90]),
                age=rng.randint(17, 58), injuries=rng.choice(LESIONES), trainer_tracking=rng.random() < 0.5,
            )
            db.add(profile)
            db.flush()
            stats["perfiles"] += 1

            # Algunos socios quedan con perfil y sin rutina (para ver ese estado en el panel del profesor).
            if i % 6 != 0:
                stats["ejercicios"] += add_routine(db, socio, profile, by_group, rng)
                stats["rutinas"] += 1

        db.commit()
        print(f"Gimnasio: {gym.name} (slug '{gym.slug}', id {gym.id})")
        for clave, valor in stats.items():
            print(f"  {clave:<11} {valor}")
        print(f"Usuarios de prueba: profe01.{gym.slug}@demo.com, socio01.{gym.slug}@demo.com, ... "
              f"contraseña {DEMO_PASSWORD}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
