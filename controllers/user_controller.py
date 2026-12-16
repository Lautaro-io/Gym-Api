from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.user_repository import UserRepository
from schemas.user_schema import UserResponse, UserRolUpdate, UserStaffCreate, UserUpdate
from security.jwt_service import get_current_user, get_current_user_allow_unpaid
from security.permissions import require_gym_owner, require_gym_owner_or_admin, require_staff
from services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user_allow_unpaid)):
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(user_update: UserUpdate,
              current_user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).update_user(current_user.id, user_update)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(data: UserStaffCreate, current_user: User = Depends(require_gym_owner),
                db: Session = Depends(get_db)) -> UserResponse:
    """El gym_owner da de alta un profesor o cliente en su gimnasio."""
    return UserService(UserRepository(db)).create_gym_user(current_user, data)


@router.get("", response_model=list[UserResponse])
def get_users(gym_id: int | None = None, current_user: User = Depends(require_staff),
              db: Session = Depends(get_db)) -> list[UserResponse]:
    """Personal: usuarios de su gimnasio. Admin: todos, o los de `?gym_id=`."""
    return UserService(UserRepository(db)).get_all_users(current_user, gym_id)


@router.get("/{id}", response_model=UserResponse)
def get_user(id: int, current_user: User = Depends(require_staff), db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).get_user(id, current_user)


@router.patch("/{id}", response_model=UserResponse)
def update_user(id: int, user_update: UserUpdate, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).update_user(id, user_update, current_user)


@router.patch("/{id}/habilitar", response_model=UserResponse)
def enable_user(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).enable_user(current_user, id)


@router.patch("/{id}/rol", response_model=UserResponse)
def update_user_rol(id: int, rol_update: UserRolUpdate, current_user: User = Depends(require_gym_owner),
                    db: Session = Depends(get_db)) -> UserResponse:
    """Solo profesor <-> cliente dentro del gimnasio. Los gym_owner se crean en /gyms/{id}/owner."""
    return UserService(UserRepository(db)).update_user_rol(current_user, id, rol_update)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> None:
    UserService(UserRepository(db)).delete_user(current_user, id)
