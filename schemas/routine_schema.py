from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from models.enums import DiaSemanaEnum
from schemas.exercise_schema import ExerciseResponse


class RoutineCreate(BaseModel):
    user_id: int = Field(..., gt=0)
    date_generated: date
    state: bool = True


class RoutineUpdate(BaseModel):
    date_generated: Optional[date] = None
    state: Optional[bool] = None


class RoutineResponse(BaseModel):
    id: int
    user_id: int
    date_generated: date
    state: bool

    model_config = ConfigDict(from_attributes=True)


class RoutineExerciseDetail(BaseModel):
    id: int
    day: DiaSemanaEnum
    sets: int
    repetitions: str
    position: int
    rest: int
    exercise: ExerciseResponse

    model_config = ConfigDict(from_attributes=True)


class RoutineDetailResponse(BaseModel):
    id: int
    user_id: int
    date_generated: date
    state: bool
    exercises: List[RoutineExerciseDetail]

    model_config = ConfigDict(from_attributes=True)


# --- Plantillas ---

class TemplateExercise(BaseModel):
    name: str
    sets: int
    repetitions: str
    rest: int
    available: bool  # False si el ejercicio ya no está en el catálogo (se saltea al aplicar)


class TemplateDay(BaseModel):
    day: str
    exercises: List[TemplateExercise]


class RoutineTemplateResponse(BaseModel):
    id: str
    name: str
    description: str
    level: str
    days_per_week: int
    days: List[TemplateDay]


class RoutineFromTemplate(BaseModel):
    user_id: int = Field(..., gt=0)
    template_id: str = Field(..., min_length=1, max_length=50)
    date_generated: date
