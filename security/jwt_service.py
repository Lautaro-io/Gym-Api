import os
from datetime import datetime, timezone, timedelta

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models.enums import UserStateEnum
from repositories.user_repository import UserRepository

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("No SECRET_KEY set in environment")

ALGORITHM = os.getenv("ALGORITHM", "HS256")
# Access token corto (se manda en cada request) + refresh token largo (solo sirve
# para pedir un access nuevo en POST /auth/refresh). Así la sesión no se corta a
# los 30 minutos y un access robado vence rápido.
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _encode(data: dict, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    to_encode.update({"type": token_type, "iat": now, "exp": now + expires_delta})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(data: dict) -> str:
    return _encode(data, ACCESS_TOKEN_TYPE, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))


def create_refresh_token(data: dict) -> str:
    return _encode(data, REFRESH_TOKEN_TYPE, timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS))


def create_token_pair(user_id: int) -> dict:
    data = {"sub": str(user_id)}
    return {
        "access_token": create_access_token(data),
        "refresh_token": create_refresh_token(data),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def decode_token(token: str, expected_type: str) -> int:
    """Valida firma, vencimiento y tipo del token; devuelve el id del usuario."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expirado",
                            headers={"WWW-Authenticate": "Bearer"})
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido",
                            headers={"WWW-Authenticate": "Bearer"})

    # Un refresh token no puede usarse como access (ni al revés).
    if payload.get("type") != expected_type:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tipo de token inválido",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        return int(payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido",
                            headers={"WWW-Authenticate": "Bearer"})


def ensure_can_access(user) -> None:
    """Bloquea usuarios dados de baja o de un gimnasio suspendido (aunque tengan token vigente)."""
    if user.state == UserStateEnum.INACTIVO:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario dado de baja")
    if user.gym is not None and not user.gym.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El gimnasio está suspendido")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    user_id = decode_token(token, ACCESS_TOKEN_TYPE)
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado",
                            headers={"WWW-Authenticate": "Bearer"})
    ensure_can_access(user)
    return user
