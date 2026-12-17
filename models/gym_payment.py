from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship

from db import Base
from models.enums import MetodoPagoEnum


class GymPayment(Base):
    """Pago de la suscripción de un gimnasio a la plataforma (lo registra el admin)."""
    __tablename__ = "gym_payment"

    id = Column(Integer, primary_key=True, index=True)
    gym_id = Column(Integer, ForeignKey("gym.id"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="USD", server_default="USD")
    payment_method = Column(Enum(MetodoPagoEnum, native_enum=False, length=20), nullable=False)
    payment_date = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    # Hasta cuándo cubre este pago (un mes desde el último vencimiento o desde hoy)
    paid_until = Column(DateTime(timezone=True), nullable=False)

    gym = relationship("Gym")
