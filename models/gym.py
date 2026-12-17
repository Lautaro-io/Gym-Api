from sqlalchemy import Boolean, Column, DateTime, Enum, Integer, String, func
from sqlalchemy.orm import relationship

from db import Base
from models.enums import PlanStatusEnum


class Gym(Base):
    __tablename__ = "gym"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(50), unique=True, index=True, nullable=False)
    address = Column(String(255), nullable=True)
    phone = Column(String(15), nullable=True)
    # active = suspensión manual del admin (independiente de la suscripción)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Suscripción a la plataforma. server_default usa el NAME (como todos los enums en la BD).
    plan_status = Column(Enum(PlanStatusEnum, native_enum=False, length=20), nullable=False,
                         default=PlanStatusEnum.ACTIVE, server_default="ACTIVE")
    trial_ends_at = Column(DateTime(timezone=True), nullable=True)

    users = relationship("User", back_populates="gym")
