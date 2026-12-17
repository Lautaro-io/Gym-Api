import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.payment_repository import PaymentRepository
from repositories.user_repository import UserRepository
from schemas.payment_schema import MembershipStatusResponse, PaymentCreate, PaymentResponse
from security.jwt_service import get_current_user
from security.permissions import require_gym_owner, require_gym_owner_or_admin
from services.payment_service import PaymentService

router = APIRouter(tags=["Payment"], prefix="/payment")


def _service(db: Session) -> PaymentService:
    return PaymentService(PaymentRepository(db), UserRepository(db))


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(payment_data: PaymentCreate, current_user: User = Depends(require_gym_owner),
                   db: Session = Depends(get_db)) -> PaymentResponse:
    return _service(db).create_payment(payment_data, current_user)


@router.get("", response_model=list[PaymentResponse], status_code=status.HTTP_200_OK)
def get_all_payments(response: Response, gym_id: int | None = None, desde: datetime.date | None = None,
                     hasta: datetime.date | None = None, user_id: int | None = None,
                     limit: int | None = Query(None, ge=1, le=500), offset: int = Query(0, ge=0),
                     current_user: User = Depends(require_gym_owner_or_admin), db: Session = Depends(get_db)):
    """gym_owner: pagos de su gimnasio. Admin: todos, o los de `?gym_id=`.

    Filtros opcionales: `desde`/`hasta` (fecha de pago, inclusive) y `user_id`. `limit`/`offset` paginan
    y el header `X-Total-Count` trae el total sin paginar.
    """
    payments, total = _service(db).search_payments(current_user, gym_id, desde, hasta, user_id, limit, offset)
    response.headers["X-Total-Count"] = str(total)
    return payments


@router.get("/me", response_model=list[PaymentResponse], status_code=status.HTTP_200_OK)
def get_my_payments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _service(db).get_payment_by_user(current_user.id)


@router.get("/me/status", response_model=MembershipStatusResponse, status_code=status.HTTP_200_OK)
def get_my_membership_status(current_user: User = Depends(get_current_user),
                             db: Session = Depends(get_db)) -> MembershipStatusResponse:
    return _service(db).get_membership_status(current_user.id)


@router.get("/{id}/status", response_model=MembershipStatusResponse, status_code=status.HTTP_200_OK)
def get_user_membership_status(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                               db: Session = Depends(get_db)) -> MembershipStatusResponse:
    """`id` es el id del usuario (socio), no del pago."""
    return _service(db).get_membership_status(id, current_user)


@router.get("/{id}", response_model=PaymentResponse, status_code=status.HTTP_200_OK)
def get_payment_by_id(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                      db: Session = Depends(get_db)):
    return _service(db).get_payment(id, current_user)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment(id: int, current_user: User = Depends(require_gym_owner),
                   db: Session = Depends(get_db)) -> None:
    _service(db).delete_payment(id, current_user)
