from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.gym_schema import (
    GymCreate,
    GymOwnerUpdate,
    GymPublicResponse,
    GymResponse,
    GymUpdate,
    SlugAvailabilityResponse,
)
from schemas.user_schema import UserCreate, UserResponse
from security.permissions import require_admin, require_gym_owner, require_gym_owner_allow_unpaid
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
