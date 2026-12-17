import datetime as dt
from collections import defaultdict

from fastapi import HTTPException

from models import GymPayment
from models.enums import PlanStatusEnum, RolEnum, UserStateEnum
from repositories.gym_payment_repository import GymPaymentRepository
from repositories.gym_repository import GymRepository
from schemas.gym_schema import GymPaymentCreate
from services.subscription import as_utc


def _add_month(d: dt.datetime) -> dt.datetime:
    """Mismo día del mes siguiente (o el último día si no existe: 31/1 → 28/2)."""
    year, month = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    for day in (d.day, 30, 29, 28):
        try:
            return d.replace(year=year, month=month, day=day)
        except ValueError:
            continue
    raise ValueError("fecha inválida")


class GymPaymentService:
    """Cobros de la plataforma a los gimnasios (suscripción) y estadísticas por gimnasio. Solo admin."""

    def __init__(self, gym_payment_repository: GymPaymentRepository, gym_repository: GymRepository):
        self.repo = gym_payment_repository
        self.gym_repository = gym_repository

    def _gym(self, gym_id: int):
        gym = self.gym_repository.get_by_id(gym_id)
        if not gym:
            raise HTTPException(status_code=404, detail="Gym not found")
        return gym

    def register_payment(self, gym_id: int, data: GymPaymentCreate) -> GymPayment:
        """Registra el pago, extiende la cobertura un mes y deja la suscripción activa."""
        gym = self._gym(gym_id)
        now = dt.datetime.now(dt.timezone.utc)
        last = self.repo.last_for_gym(gym_id)
        start = max(now, as_utc(last.paid_until)) if last else now
        paid_until = as_utc(data.paid_until) if data.paid_until else _add_month(start)
        payment = self.repo.create(GymPayment(gym_id=gym_id, amount=data.amount, currency=data.currency.upper(),
                                              payment_method=data.payment_method, paid_until=paid_until))
        gym.plan_status = PlanStatusEnum.ACTIVE
        self.gym_repository.update(gym)
        return payment

    def search(self, gym_id=None, desde=None, hasta=None, limit=None, offset=0):
        return self.repo.search(gym_id, desde, hasta, limit, offset)

    def delete_payment(self, payment_id: int) -> None:
        payment = self.repo.get_by_id(payment_id)
        if not payment:
            raise HTTPException(status_code=404, detail="Payment not found")
        self.repo.delete(payment)

    def stats(self) -> list[dict]:
        """Por gimnasio: cantidad de socios (activos y pendientes) y de profesores, y hasta cuándo está pago."""
        counts: dict[int, dict] = defaultdict(lambda: {"members": 0, "active_members": 0, "pending_members": 0,
                                                       "professors": 0})
        for gym_id, rol, state, n in self.repo.member_counts():
            c = counts[gym_id]
            if rol == RolEnum.CLIENTE:
                c["members"] += n
                if state == UserStateEnum.HABILITADO_ENTRENAR:
                    c["active_members"] += n
                elif state == UserStateEnum.PENDIENTE_HABILITACION:
                    c["pending_members"] += n
            elif rol == RolEnum.PROFESOR:
                c["professors"] += n
        result = []
        for gym in self.gym_repository.get_all():
            last = self.repo.last_for_gym(gym.id)
            result.append({"gym_id": gym.id, **counts[gym.id], "paid_until": last.paid_until if last else None})
        return result
