from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field

from models.enums import MetodoPagoEnum, PlanStatusEnum
from schemas.user_schema import TokenResponse, UserCreate
from services.subscription import allows_access, days_left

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
    # Suscripción: el admin activa a mano mientras no haya cobro automático.
    plan_status: Optional[PlanStatusEnum] = None
    trial_ends_at: Optional[datetime] = None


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
    plan_status: PlanStatusEnum
    trial_ends_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def trial_days_left(self) -> Optional[int]:
        """Días de prueba restantes (solo si plan_status=trial)."""
        return days_left(self.plan_status, self.trial_ends_at)

    @computed_field
    @property
    def has_access(self) -> bool:
        """False si la prueba venció o la suscripción está cancelada (el front muestra el paywall)."""
        return self.active and allows_access(self.plan_status, self.trial_ends_at)


class GymPublicResponse(BaseModel):
    """Lo mínimo para la pantalla de registro (sin auth)."""
    name: str
    slug: str

    model_config = ConfigDict(from_attributes=True)


class SlugAvailabilityResponse(BaseModel):
    slug: str
    available: bool


class TrialSignupRequest(BaseModel):
    """Alta pública de la prueba gratis: el gimnasio y la cuenta de su dueño."""
    gym: GymCreate
    owner: UserCreate


class TrialSignupResponse(TokenResponse):
    """Tokens de la sesión del nuevo gym_owner (login automático) + el gimnasio creado."""
    gym: GymResponse


# --- Cobros de la plataforma a los gimnasios (admin) ---

class GymPaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    currency: str = Field("USD", min_length=3, max_length=3)
    payment_method: MetodoPagoEnum
    # Hasta cuándo cubre; sin valor: un mes desde el último vencimiento (o desde hoy)
    paid_until: Optional[datetime] = None


class GymPaymentResponse(BaseModel):
    id: int
    gym_id: int
    amount: Decimal
    currency: str
    payment_method: MetodoPagoEnum
    payment_date: datetime
    paid_until: datetime

    model_config = ConfigDict(from_attributes=True)


class GymStatsResponse(BaseModel):
    """Solo cantidades: el admin no ve los datos personales de socios ni profesores."""
    gym_id: int
    members: int
    active_members: int
    pending_members: int
    professors: int
    paid_until: Optional[datetime] = None
