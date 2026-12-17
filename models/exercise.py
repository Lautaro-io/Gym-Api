from sqlalchemy import Column, Integer, String, Enum
from sqlalchemy.orm import relationship

from db import Base
from models.enums import GrupoMuscularEnum


class Exercise(Base):
    __tablename__ = "exercise"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    muscular_group = Column(Enum(GrupoMuscularEnum, native_enum=False, length=20), nullable=False, default=GrupoMuscularEnum.PECHO)
    # Imagen: URL externa o archivo subido (/media/exercises/...). Video: link de YouTube canónico.
    image_url = Column(String(500), nullable=True)
    video_url = Column(String(500), nullable=True)
    # Músculos para el mapa muscular: values de MusculoEnum separados por coma
    # (ej. "pecho,triceps"). Los schemas los exponen como lista.
    primary_muscles = Column(String(255), nullable=True)
    secondary_muscles = Column(String(255), nullable=True)

    routines = relationship(
        "RoutineExercise",
        back_populates="exercise"
    )

