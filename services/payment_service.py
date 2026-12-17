from datetime import datetime, timezone
from math import ceil

from fastapi import HTTPException

from models import Payment, User
from repositories.payment_repository import PaymentRepository
from repositories.user_repository import UserRepository
from schemas.payment_schema import MembershipStatusResponse, PaymentCreate
from services.scope import ensure_same_gym, gym_filter


class PaymentService:

    def __init__(self, payment_repository: PaymentRepository, user_repository: UserRepository):
        self.payment_repository = payment_repository
        self.user_repository = user_repository

    def _get_user_in_scope(self, user_id: int, current_user: User | None) -> User:
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if current_user is not None:
            ensure_same_gym(current_user, user)
        return user

    def get_payment(self, payment_id: int, current_user: User) -> Payment:
        payment = self.payment_repository.get_by_id(payment_id)
        if not payment:
            raise HTTPException(status_code=404, detail="Payment not found")
        ensure_same_gym(current_user, payment.user, detail="Payment not found")
        return payment

    def get_all_payments(self, current_user: User, gym_id: int | None = None) -> list[Payment]:
        return self.payment_repository.get_all_payments(gym_filter(current_user, gym_id))

    def search_payments(self, current_user: User, gym_id: int | None = None, desde=None, hasta=None,
                        user_id: int | None = None, limit: int | None = None, offset: int = 0) -> tuple[list[Payment], int]:
        return self.payment_repository.search(gym_filter(current_user, gym_id), desde, hasta, user_id, limit, offset)

    def get_payment_by_user(self, user_id: int) -> list[Payment]:
        self._get_user_in_scope(user_id, None)
        return self.payment_repository.get_by_user(user_id)

    def create_payment(self, payment_data: PaymentCreate, current_user: User) -> Payment:
        self._get_user_in_scope(payment_data.user_id, current_user)
        if self._as_utc(payment_data.expiration_date) <= datetime.now(timezone.utc):
            raise HTTPException(status_code=422, detail="expiration_date must be in the future")
        payment = Payment(**payment_data.model_dump())
        return self.payment_repository.create_payment(payment)

    def delete_payment(self, payment_id: int, current_user: User) -> None:
        payment = self.get_payment(payment_id, current_user)
        self.payment_repository.delete_payment(payment)

    def get_membership_status(self, user_id: int, current_user: User | None = None) -> MembershipStatusResponse:
        self._get_user_in_scope(user_id, current_user)
        current_payment = self.payment_repository.get_max_expiration_by_user(user_id)
        if not current_payment:
            return MembershipStatusResponse(vigente=False, expiration_date=None, dias_restantes=0)
        expiration = self._as_utc(current_payment.expiration_date)
        now = datetime.now(timezone.utc)
        remaining_seconds = (expiration - now).total_seconds()
        return MembershipStatusResponse(
            vigente=remaining_seconds > 0,
            expiration_date=expiration,
            dias_restantes=max(0, ceil(remaining_seconds / 86400)),
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
