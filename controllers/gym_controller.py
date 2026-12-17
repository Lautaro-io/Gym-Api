import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.gym_payment_repository import GymPaymentRepository
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.gym_schema import (
    GymCreate,
    GymOwnerUpdate,
    GymPaymentCreate,
    GymPaymentResponse,
    GymPublicResponse,
    GymResponse,
    GymUpdate,
    SlugAvailabilityResponse,
    GymStatsResponse,
)
from schemas.user_schema import UserCreate, UserResponse
from security.permissions import require_admin, require_gym_owner, require_gym_owner_allow_unpaid
from services.gym_payment_service import GymPaymentService
from services.gym_service import GymService

router = APIRouter(prefix="/gyms", tags=["Gyms"])


def _service(db: Session) -> GymService:
    return GymService(GymRepository(db), UserRepository(db))


# --- Rutas estáticas antes de /{id} ---

@router.get("/public/{slug}", response_model=GymPublicResponse)
def get_public_gym(slug: str, db: Session = Depends(get_db)) -> GymPublicResponse:
    """Sin auth: la pantalla de registro valida el slug y muestra el nombre del gimnasio."""
    return _service(db).get_public_gym(slug)


@router.get("/slug-available", response_model=SlugAvailabilityResponse)
def slug_available(slug: str = Query(..., min_length=1, max_length=50),
                   db: Session = Depends(get_db)) -> SlugAvailabilityResponse:
    """Sin auth: el wizard de prueba gratis valida el slug mientras se escribe."""
    return SlugAvailabilityResponse(slug=slug, available=_service(db).is_slug_available(slug))


@router.get("/me", response_model=GymResponse)
def get_my_gym(current_user: User = Depends(require_gym_owner_allow_unpaid),
               db: Session = Depends(get_db)) -> GymResponse:
    """Datos y estado de la suscripción. Funciona aunque la prueba haya vencido (paywall)."""
    return _service(db).get_my_gym(current_user)


@router.patch("/me", response_model=GymResponse)
def update_my_gym(data: GymOwnerUpdate, current_user: User = Depends(require_gym_owner),
                  db: Session = Depends(get_db)) -> GymResponse:
    return _service(db).update_gym(current_user.gym_id, data)


# --- Administración de la plataforma (solo admin) ---

def _payments(db: Session) -> GymPaymentService:
    return GymPaymentService(GymPaymentRepository(db), GymRepository(db))


@router.get("/stats", response_model=list[GymStatsResponse])
def gym_stats(current_user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Por gimnasio: cantidad de socios y profesores y hasta cuándo pagó. Sin datos personales."""
    return _payments(db).stats()


@router.get("/payments", response_model=list[GymPaymentResponse])
def list_gym_payments(response: Response, gym_id: int | None = None, desde: datetime.date | None = None,
                      hasta: datetime.date | None = None, limit: int | None = Query(None, ge=1, le=500),
                      offset: int = Query(0, ge=0), current_user: User = Depends(require_admin),
                      db: Session = Depends(get_db)):
    """Cobros de la plataforma (suscripciones), más nuevos primero. Filtros como /payment + X-Total-Count."""
    payments, total = _payments(db).search(gym_id, desde, hasta, limit, offset)
    response.headers["X-Total-Count"] = str(total)
    return payments


@router.delete("/payments/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_gym_payment(payment_id: int, current_user: User = Depends(require_admin),
                       db: Session = Depends(get_db)) -> None:
    _payments(db).delete_payment(payment_id)


@router.post("/{id}/payments", response_model=GymPaymentResponse, status_code=status.HTTP_201_CREATED)
def register_gym_payment(id: int, data: GymPaymentCreate, current_user: User = Depends(require_admin),
                         db: Session = Depends(get_db)):
    """Registra el pago de la suscripción: cubre un mes más y deja el gimnasio activo."""
    return _payments(db).register_payment(id, data)


@router.post("", response_model=GymResponse, status_code=status.HTTP_201_CREATED)
def create_gym(data: GymCreate, current_user: User = Depends(require_admin),
               db: Session = Depends(get_db)) -> GymResponse:
    return _service(db).create_gym(data)


@router.get("", response_model=list[GymResponse])
def get_gyms(current_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[GymResponse]:
    return _service(db).get_all_gyms()


@router.get("/{id}", response_model=GymResponse)
def get_gym(id: int, current_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> GymResponse:
    return _service(db).get_gym(id)


@router.patch("/{id}", response_model=GymResponse)
def update_gym(id: int, data: GymUpdate, current_user: User = Depends(require_admin),
               db: Session = Depends(get_db)) -> GymResponse:
    return _service(db).update_gym(id, data)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_gym(id: int, current_user: User = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    """Baja lógica (active=false). Se reactiva con PATCH /gyms/{id} {"active": true}."""
    _service(db).deactivate_gym(id)


@router.post("/{id}/owner", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_gym_owner(id: int, data: UserCreate, current_user: User = Depends(require_admin),
                     db: Session = Depends(get_db)) -> UserResponse:
    """Crea la cuenta gym_owner que va a administrar ese gimnasio."""
    return _service(db).create_gym_owner(id, data)
