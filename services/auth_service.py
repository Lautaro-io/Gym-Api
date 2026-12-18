import os

from fastapi import HTTPException
from starlette import status

from models import User
from models.enums import RolEnum, UserStateEnum
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.user_schema import UserCreate, UserRegister, UserResponse
from security.jwt_service import (
    REFRESH_TOKEN_TYPE,
    create_reset_token,
    create_token_pair,
    decode_reset_token,
    decode_token_payload,
    ensure_can_access,
    ensure_password_unchanged,
    password_fingerprint,
)
from services.password_service import hash_password, verify_password


def ensure_unique_user_data(user_repository: UserRepository, data: UserCreate) -> None:
    """409 si el email, DNI o teléfono ya están usados (únicos en todo el sistema)."""
    if user_repository.get_by_email(data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese email")
    if user_repository.get_by_dni(data.dni):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese DNI")
    if user_repository.get_by_phone(data.phone):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese teléfono")


def build_user(data: UserCreate, rol: RolEnum, state: UserStateEnum, gym_id: int | None) -> User:
    return User(
        dni=data.dni,
        name=data.name,
        lastname=data.lastname,
        phone=data.phone,
        email=data.email,
        hashed_password=hash_password(data.password),
        rol=rol,
        state=state,
        gym_id=gym_id,
    )


class AuthService:

    def __init__(self, user_repository: UserRepository, gym_repository: GymRepository | None = None):
        self.user_repository = user_repository
        self.gym_repository = gym_repository

    def register(self, data: UserRegister) -> User:
        """Auto-registro público: siempre cliente pendiente, dentro del gimnasio del slug."""
        gym = self.gym_repository.get_by_slug(data.gym_slug)
        if not gym:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gimnasio no encontrado")
        if not gym.active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El gimnasio está suspendido")

        ensure_unique_user_data(self.user_repository, data)
        user = build_user(data, RolEnum.CLIENTE, UserStateEnum.PENDIENTE_HABILITACION, gym.id)
        return self.user_repository.create(user)

    def update_password(self, user_id: int, old_password: str, new_password: str, remember: bool = False) -> dict:
        """Cambia la clave propia. Cierra las demás sesiones y devuelve el usuario + un par de tokens nuevo."""
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
        if not verify_password(old_password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Contraseña incorrecta")

        user.hashed_password = hash_password(new_password)
        self.user_repository.update(user)
        return {**UserResponse.model_validate(user).model_dump(),
                **create_token_pair(user.id, user.hashed_password, remember=remember)}

    # --- Olvidé mi contraseña ---

    def password_reset_link(self, email: str) -> tuple[User, str] | None:
        """El link para restablecer, o None si el email no existe o la cuenta está dada de baja.

        El controller responde igual en ambos casos, para no revelar qué emails existen.
        """
        user = self.user_repository.get_by_email(email)
        if not user or user.state == UserStateEnum.INACTIVO:
            return None
        token = create_reset_token(user.id, user.hashed_password)
        frontend = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
        return user, f"{frontend}/restablecer?token={token}"

    def reset_password(self, token: str, new_password: str) -> User:
        user_id, fingerprint = decode_reset_token(token)
        user = self.user_repository.get_by_id(user_id)
        if not user or password_fingerprint(user.hashed_password) != fingerprint:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El link es inválido o venció")
        user.hashed_password = hash_password(new_password)
        return self.user_repository.update(user)

    def login(self, email: str, password: str, remember: bool = False) -> dict:
        user = self.user_repository.get_by_email(email)
        # Mismo 401 para email inexistente y contraseña mala: no revela qué emails existen.
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email o contraseña incorrectos",
                headers={"WWW-Authenticate": "Bearer"},
            )
        # El gym_owner puede entrar con la suscripción vencida (para ver la pantalla de pago).
        ensure_can_access(user, allow_unpaid=user.rol == RolEnum.GYM_OWNER)
        return create_token_pair(user.id, user.hashed_password, remember=remember)

    def refresh(self, refresh_token: str) -> dict:
        """Canjea un refresh token válido por un par nuevo (access + refresh)."""
        user_id, payload = decode_token_payload(refresh_token, REFRESH_TOKEN_TYPE)
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado",
                                headers={"WWW-Authenticate": "Bearer"})
        ensure_password_unchanged(user, payload)
        ensure_can_access(user, allow_unpaid=user.rol == RolEnum.GYM_OWNER)
        return create_token_pair(user.id, user.hashed_password, remember=bool(payload.get("rem", False)))
