from datetime import datetime, timezone

from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from db import Base
from models.enums import MetodoPagoEnum


class Payment(Base):
    __tablename__ = "payment"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False, index=True)

    amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(Enum(MetodoPagoEnum, native_enum=False, length=20), nullable=False)

    # La hora la pone Python en UTC (no depende del reloj ni de la zona del servidor de base)
    payment_date = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now())
    expiration_date = Column(DateTime(timezone=True), nullable=False)

    user = relationship("User", back_populates="payments")