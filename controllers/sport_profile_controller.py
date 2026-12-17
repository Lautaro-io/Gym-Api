from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.sport_profile_repository import SportProfileRepository
from repositories.user_repository import UserRepository
from schemas.sport_profile_schema import SportProfileCreate, SportProfileResponse, SportProfileUpdate
from security.jwt_service import get_current_user
from security.permissions import require_gym_owner, require_profesor
from services.sport_profile_service import SportProfileService

router = APIRouter(prefix="/sport-profiles", tags=["Sport Profiles"])


def _service(db: Session) -> SportProfileService:
    return SportProfileService(SportProfileRepository(db), UserRepository(db))


@router.post("", response_model=SportProfileResponse, status_code=status.HTTP_201_CREATED)
def create_sport_profile(sport_data: SportProfileCreate, current_user: User = Depends(require_gym_owner),
                         db: Session = Depends(get_db)) -> SportProfileResponse:
    return _service(db).create_sport_profile(sport_data, current_user)


@router.get("", response_model=list[SportProfileResponse])
def get_sport_profiles(gym_id: int | None = None, current_user: User = Depends(require_profesor),
                       db: Session = Depends(get_db)) -> list[SportProfileResponse]:
    return _service(db).get_all_sport_profiles(current_user, gym_id)


@router.get("/me", response_model=list[SportProfileResponse])
def get_my_sport_profiles(current_user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)) -> list[SportProfileResponse]:
    return _service(db).get_sport_profiles_by_user(current_user.id)


@router.get("/{id}", response_model=SportProfileResponse)
def get_sport_profile(id: int, current_user: User = Depends(require_profesor),
                      db: Session = Depends(get_db)) -> SportProfileResponse:
    return _service(db).get_sport_profile(id, current_user)


@router.patch("/{id}", response_model=SportProfileResponse)
def update_sport_profile(id: int, sport_data: SportProfileUpdate, current_user: User = Depends(require_gym_owner),
                         db: Session = Depends(get_db)) -> SportProfileResponse:
    return _service(db).update_sport_profile(id, sport_data, current_user)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sport_profile(id: int, current_user: User = Depends(require_gym_owner),
                         db: Session = Depends(get_db)) -> None:
    _service(db).delete_sport_profile(id, current_user)
