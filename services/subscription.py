"""Reglas de la suscripción de un gimnasio a la plataforma (prueba gratis incluida).

Sin cron: el vencimiento de la prueba se calcula en cada request comparando
`trial_ends_at` con la hora actual.

Acceso:
- ACTIVE y PAST_DUE: entran (PAST_DUE solo muestra un aviso en el front).
- TRIAL: entra mientras `trial_ends_at` no haya pasado.
- TRIAL vencido o CANCELLED: bloqueado con 402. El gym_owner igual puede loguearse y
  ver /users/me y /gyms/me, para que el front le muestre la pantalla de suscripción.
"""
from datetime import datetime, timedelta, timezone
from math import ceil

from models import Gym
from models.enums import PlanStatusEnum

TRIAL_DAYS = 30


def as_utc(value: datetime) -> datetime:
    # SQLite (tests) devuelve fechas naive; SQL Server las devuelve con zona.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def new_trial_end(now: datetime | None = None) -> datetime:
    return (now or datetime.now(timezone.utc)) + timedelta(days=TRIAL_DAYS)


def days_left(plan_status: PlanStatusEnum, trial_ends_at: datetime | None) -> int | None:
    """Días que le quedan a la prueba (redondeado hacia arriba). None si no está en prueba."""
    if plan_status != PlanStatusEnum.TRIAL or trial_ends_at is None:
        return None
    remaining = (as_utc(trial_ends_at) - datetime.now(timezone.utc)).total_seconds()
    return max(0, ceil(remaining / 86400))


def allows_access(plan_status: PlanStatusEnum, trial_ends_at: datetime | None) -> bool:
    if plan_status in (PlanStatusEnum.ACTIVE, PlanStatusEnum.PAST_DUE):
        return True
    if plan_status == PlanStatusEnum.TRIAL:
        return trial_ends_at is not None and as_utc(trial_ends_at) > datetime.now(timezone.utc)
    return False


def trial_days_left(gym: Gym) -> int | None:
    return days_left(gym.plan_status, gym.trial_ends_at)


def subscription_allows_access(gym: Gym) -> bool:
    return allows_access(gym.plan_status, gym.trial_ends_at)


def subscription_block_detail(gym: Gym) -> str:
    if gym.plan_status == PlanStatusEnum.TRIAL:
        return "La prueba gratis terminó. Suscribite para seguir usando el sistema."
    return "La suscripción del gimnasio no está activa."
