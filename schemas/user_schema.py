from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from models.enums import RolEnum, UserStateEnum


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    name: str = Field(..., min_length=3, max_length=100)
    lastname: str = Field(..., min_length=3, max_length=100)
    dni: str = Field(..., min_length=7, max_length=8)
    phone: str = Field(..., min_length=9, max_length=15)


class UserRegister(UserCreate):
    """Auto-registro público: el socio elige su gimnasio por slug."""
    gym_slug: str = Field(..., min_length=2, max_length=50)


class UserStaffCreate(UserCreate):
    """Alta hecha por el gym_owner dentro de su gimnasio."""
    rol: Literal[RolEnum.PROFESOR, RolEnum.CLIENTE] = RolEnum.CLIENTE


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    name :str
    lastname: str
    dni: str
    phone: Optional[str] = None
    rol: RolEnum
    state: UserStateEnum
    register_date: datetime
    gym_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class UserRolUpdate(BaseModel):
    rol: RolEnum


class UserPasswordReset(BaseModel):
    """Clave nueva que pone el admin (a un dueño) o el dueño (a un socio o profesor)."""
    new_password: str = Field(..., min_length=8, max_length=128)


class UserPasswordUpdate(BaseModel):
    old_password: str = Field(..., min_length=8, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    # "Recordarme" de la sesión actual: define cuánto dura el refresh nuevo que se devuelve.
    remember: bool = False

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    lastname: Optional[str] = Field(None, min_length=3, max_length=100)
    dni: Optional[str] = Field(None, min_length=7, max_length=8)
    phone: Optional[str] = Field(None, min_length=9, max_length=15)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordChangeResponse(UserResponse, TokenResponse):
    """El usuario y un par de tokens nuevo: cambiar la clave cierra las sesiones anteriores."""


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)
