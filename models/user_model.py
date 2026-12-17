from sqlalchemy import *
from sqlalchemy.orm import relationship

from db import Base
from models.enums import RolEnum, UserStateEnum


class User(Base):
    __tablename__ = "user"
    id = Column(Integer, primary_key=True, index=True)
    dni = Column(String(8), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    lastname = Column(String(100), nullable=False)
    phone = Column(String(15), unique=True, index=True, nullable=True)
    email = Column(String(150), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    # length=20: el NAME más largo (GYM_OWNER) no entra en el VARCHAR(8) original
    rol = Column(Enum(RolEnum, native_enum=False, length=20), nullable=False, default=RolEnum.CLIENTE)
    state = Column(Enum(UserStateEnum, native_enum=False, length=30), nullable=False, default=UserStateEnum.PENDIENTE_HABILITACION)
    register_date = Column(DateTime(timezone=True), server_default=func.now())
    # NULL solo para el admin de plataforma; el resto pertenece a un gimnasio
    gym_id = Column(Integer, ForeignKey("gym.id"), nullable=True, index=True)

    gym = relationship("Gym", back_populates="users")

    routines = relationship("Routine", back_populates="user", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="user", cascade="all, delete-orphan")
    sport_profiles = relationship(
        "SportProfile", back_populates="user", cascade="all, delete-orphan"
    )
