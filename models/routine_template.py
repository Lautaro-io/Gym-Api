from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from db import Base


class RoutineTemplate(Base):
    """Plantilla de rutina propia de un gimnasio (la arma el dueño o un profesor).

    Las plantillas de GymSystem (iguales para todos) están en código: services/routine_templates.py.
    """
    __tablename__ = "routine_template"

    id = Column(Integer, primary_key=True, index=True)
    gym_id = Column(Integer, ForeignKey("gym.id"), nullable=False, index=True)
    created_by = Column(Integer, ForeignKey("user.id"), nullable=True)
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    level = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    author = relationship("User")
    exercises = relationship("RoutineTemplateExercise", back_populates="template", cascade="all, delete-orphan",
                             order_by="(RoutineTemplateExercise.day, RoutineTemplateExercise.position)")


class RoutineTemplateExercise(Base):
    __tablename__ = "routine_template_exercise"

    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("routine_template.id", ondelete="CASCADE"), nullable=False, index=True)
    # si el admin borra el ejercicio del catálogo, sale de las plantillas (no rompe el borrado)
    exercise_id = Column(Integer, ForeignKey("exercise.id", ondelete="CASCADE"), nullable=False)
    day = Column(String(10), nullable=False)
    sets = Column(Integer, nullable=False)
    repetitions = Column(String(20), nullable=False)
    rest = Column(Integer, nullable=False)
    position = Column(Integer, nullable=False)

    template = relationship("RoutineTemplate", back_populates="exercises")
    exercise = relationship("Exercise")
