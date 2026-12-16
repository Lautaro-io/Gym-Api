from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

# slug: minúsculas, números y guiones (ej. "gym-centro"). Es lo que usa el registro público.
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class GymCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    slug: str = Field(..., min_length=2, max_length=50, pattern=SLUG_PATTERN)
    address: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=15)


class GymUpdate(BaseModel):
    """PATCH del admin de plataforma (puede suspender/reactivar con `active`)."""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    slug: Optional[str] = Field(None, min_length=2, max_length=50, pattern=SLUG_PATTERN)
    address: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=15)
    active: Optional[bool] = None


class GymOwnerUpdate(BaseModel):
    """PATCH /gyms/me: el gym_owner edita datos de contacto, no el slug ni el estado."""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    address: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=15)


class GymResponse(BaseModel):
    id: int
    name: str
    slug: str
    address: Optional[str] = None
    phone: Optional[str] = None
    active: bool
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class GymPublicResponse(BaseModel):
    """Lo mínimo para la pantalla de registro (sin auth)."""
    name: str
    slug: str

    model_config = ConfigDict(from_attributes=True)
