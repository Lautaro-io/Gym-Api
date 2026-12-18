import hashlib
import os
from datetime import datetime, timezone, timedelta

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models.enums import RolEnum, UserStateEnum
from services.subscription import subscription_allows_access, subscription_block_detail
from repositories.user_repository import UserRepository

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("No SECRET_KEY set in environment")

# Fijo en el código: que el algoritmo salga del entorno abre la puerta a "none" o a uno débil.
ALGORITHM = "HS256"
# Access token corto (se manda en cada request) + refresh token largo (solo sirve
# para pedir un access nuevo en POST /auth/refresh). Así la sesión no se corta a
# los 30 minutos y un access robado vence rápido.
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))
# "Recordarme": el refresh dura más y cada refresh lo renueva, así una sesión en uso no vence nunca
REFRESH_TOKEN_REMEMBER_DAYS = int(os.getenv("REFRESH_TOKEN_REMEMBER_DAYS", 30))

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"
RESET_TOKEN_TYPE = "reset"
RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", 30))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _encode(data: dict, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    to_encode.update({"type": token_type, "iat": now, "exp": now + expires_delta})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(data: dict) -> str:
    return _encode(data, ACCESS_TOKEN_TYPE, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))


def create_refresh_token(data: dict, remember: bool = False) -> str:
    days = REFRESH_TOKEN_REMEMBER_DAYS if remember else REFRESH_TOKEN_EXPIRE_DAYS
    return _encode({**data, "rem": remember}, REFRESH_TOKEN_TYPE, timedelta(days=days))


def create_token_pair(user_id: int, hashed_password: str | None = None, remember: bool = False) -> dict:
    """`hashed_password` agrega la huella de la clave (`pwh`): al cambiarla, estos tokens dejan de servir."""
    data = {"sub": str(user_id)}
    if hashed_password:
        data["pwh"] = password_fingerprint(hashed_password)
    return {
        "access_token": create_access_token(data),
        "refresh_token": create_refresh_token(data, remember),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def password_fingerprint(hashed_password: str) -> str:
    """Huella corta del hash actual: cambia al cambiar la contraseña, así el link de reset sirve una vez."""
    return hashlib.sha256(hashed_password.encode()).hexdigest()[:16]


def create_reset_token(user_id: int, hashed_password: str) -> str:
    return _encode({"sub": str(user_id), "pwh": password_fingerprint(hashed_password)},
                   RESET_TOKEN_TYPE, timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES))


def decode_reset_token(token: str) -> tuple[int, str]:
    """Devuelve (user_id, huella). Cualquier problema → 400 con un mensaje único."""
    invalid = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El link es inválido o venció")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != RESET_TOKEN_TYPE:
            raise invalid
        return int(payload["sub"]), str(payload["pwh"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise invalid


def decode_token(token: str, expected_type: str) -> int:
    """Valida firma, vencimiento y tipo del token; devuelve el id del usuario."""
    return decode_token_payload(token, expected_type)[0]


def decode_token_payload(token: str, expected_type: str) -> tuple[int, dict]:
    """Como decode_token, pero devuelve también el payload (para chequear la huella `pwh`)."""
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
        return int(payload.get("sub")), payload
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido",
                            headers={"WWW-Authenticate": "Bearer"})


def ensure_can_access(user, allow_unpaid: bool = False) -> None:
    """Bloquea (aunque el token esté vigente) a:

    - usuarios dados de baja → 403;
    - usuarios de un gimnasio suspendido por el admin → 403;
    - usuarios de un gimnasio sin suscripción válida (prueba vencida o cancelada) → 402.
      `allow_unpaid=True` deja pasar ese caso (lo usan las rutas mínimas del gym_owner
      para poder ver su estado y suscribirse).
    """
    if user.state == UserStateEnum.INACTIVO:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario dado de baja")
    gym = user.gym
    if gym is None:
        return
    if not gym.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El gimnasio está suspendido")
    if not allow_unpaid and not subscription_allows_access(gym):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=subscription_block_detail(gym))


def ensure_password_unchanged(user, payload: dict) -> None:
    """401 si el token se emitió antes del último cambio de clave (la huella `pwh` ya no coincide).

    Los tokens sin `pwh` (emitidos antes de este chequeo) se aceptan hasta que vencen solos.
    """
    pwh = payload.get("pwh")
    if pwh is not None and pwh != password_fingerprint(user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="La sesión se cerró porque cambió la contraseña",
                            headers={"WWW-Authenticate": "Bearer"})


def _load_user(token: str, db: Session):
    user_id, payload = decode_token_payload(token, ACCESS_TOKEN_TYPE)
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado",
                            headers={"WWW-Authenticate": "Bearer"})
    ensure_password_unchanged(user, payload)
    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    user = _load_user(token, db)
    ensure_can_access(user)
    return user


def get_current_user_allow_unpaid(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """Como get_current_user, pero deja pasar al gym_owner de un gimnasio con la suscripción vencida."""
    user = _load_user(token, db)
    ensure_can_access(user, allow_unpaid=user.rol == RolEnum.GYM_OWNER)
    return user
