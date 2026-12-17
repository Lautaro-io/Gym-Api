import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from models import GymPayment, User


class GymPaymentRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, payment: GymPayment) -> GymPayment:
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def get_by_id(self, payment_id: int) -> GymPayment | None:
        return self.db.query(GymPayment).filter(GymPayment.id == payment_id).first()

    def delete(self, payment: GymPayment) -> None:
        self.db.delete(payment)
        self.db.commit()

    def last_for_gym(self, gym_id: int) -> GymPayment | None:
        return (self.db.query(GymPayment).filter(GymPayment.gym_id == gym_id)
                .order_by(GymPayment.paid_until.desc()).first())

    def search(self, gym_id: int | None = None, desde: datetime.date | None = None, hasta: datetime.date | None = None,
               limit: int | None = None, offset: int = 0) -> tuple[list[GymPayment], int]:
        query = self.db.query(GymPayment)
        if gym_id is not None:
            query = query.filter(GymPayment.gym_id == gym_id)
        if desde is not None:
            query = query.filter(GymPayment.payment_date >= datetime.datetime.combine(desde, datetime.time.min))
        if hasta is not None:
            query = query.filter(GymPayment.payment_date < datetime.datetime.combine(hasta + datetime.timedelta(days=1), datetime.time.min))
        total = query.count()
        query = query.order_by(GymPayment.payment_date.desc(), GymPayment.id.desc()).offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return query.all(), total

    def member_counts(self) -> list[tuple[int, str, str, int]]:
        """(gym_id, rol, state, cantidad) de todos los usuarios con gimnasio: solo cantidades, sin datos personales."""
        rows = (self.db.query(User.gym_id, User.rol, User.state, func.count(User.id))
                .filter(User.gym_id.isnot(None)).group_by(User.gym_id, User.rol, User.state).all())
        return [(g, r, s, n) for g, r, s, n in rows]
