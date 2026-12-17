import datetime

from sqlalchemy.orm import Session

from models import Payment, User


class PaymentRepository:
    def __init__(self , db : Session):
        self.db = db

    def create_payment(self, payment: Payment) -> Payment:
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def get_all_payments(self, gym_id: int | None = None) -> list[Payment]:
        return self.search(gym_id)[0]

    def search(self, gym_id: int | None = None, desde: datetime.date | None = None, hasta: datetime.date | None = None,
               user_id: int | None = None, limit: int | None = None, offset: int = 0) -> tuple[list[Payment], int]:
        """Pagos filtrados por fecha de pago (`desde`/`hasta` inclusive), más nuevos primero."""
        query = self.db.query(Payment)
        if gym_id is not None:
            query = query.join(User, Payment.user_id == User.id).filter(User.gym_id == gym_id)
        if desde is not None:
            query = query.filter(Payment.payment_date >= datetime.datetime.combine(desde, datetime.time.min))
        if hasta is not None:
            query = query.filter(Payment.payment_date < datetime.datetime.combine(hasta + datetime.timedelta(days=1), datetime.time.min))
        if user_id is not None:
            query = query.filter(Payment.user_id == user_id)
        total = query.count()
        query = query.order_by(Payment.payment_date.desc(), Payment.id.desc()).offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return query.all(), total

    def get_by_id(self, payment_id: int) -> Payment | None:
        return self.db.query(Payment).filter(Payment.id == payment_id).first()

    def get_by_user(self, user_id: int) -> list[Payment]:
        return self.db.query(Payment).filter(Payment.user_id == user_id).all()

    def get_max_expiration_by_user(self, user_id: int) -> Payment | None:
        return self.db.query(Payment).filter(Payment.user_id==user_id).order_by(Payment.expiration_date.desc()).first()

    def delete_payment(self, payment: Payment) -> None:
        self.db.delete(payment)
        self.db.commit()

