from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.user_schema import (
    RefreshRequest,
    TokenResponse,
    UserPasswordUpdate,
    UserRegister,
    UserResponse,
)
from security.jwt_service import get_current_user
from services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _service(db: Session) -> AuthService:
    return AuthService(UserRepository(db), GymRepository(db))


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user: UserRegister, db: Session = Depends(get_db)):
    """Auto-registro de socios: requiere el `gym_slug` del gimnasio."""
    return _service(db).register(user)


@router.patch("/password", response_model=UserResponse, status_code=status.HTTP_200_OK)
def update_password(data: UserPasswordUpdate, current_user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    return _service(db).update_password(current_user.id, data.old_password, data.new_password)


@router.post("/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Form OAuth2 (`username`=email). Devuelve access token (corto) + refresh token (largo)."""
    return _service(db).login(form_data.username, form_data.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    """Canjea el refresh token por un par nuevo. El front lo llama cuando el access da 401."""
    return _service(db).refresh(data.refresh_token)
