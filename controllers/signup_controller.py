from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.gym_schema import TrialSignupRequest, TrialSignupResponse
from security.rate_limit import limit_by_ip
from services.gym_service import GymService

router = APIRouter(prefix="/signup", tags=["Signup"])


@router.post("/trial", response_model=TrialSignupResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(limit_by_ip("signup", 5, 3600))])
def signup_trial(data: TrialSignupRequest, db: Session = Depends(get_db)) -> TrialSignupResponse:
    """Prueba gratis de 30 días (público).

    Crea el gimnasio (`plan_status=trial`) y su cuenta `gym_owner`, y devuelve la sesión
    iniciada (access + refresh) para entrar directo al panel.
    Slug, email, DNI o teléfono repetidos → 409.
    """
    return GymService(GymRepository(db), UserRepository(db)).signup_trial(data)
