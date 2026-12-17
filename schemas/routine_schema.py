from datetime import date
from typing import List, Literal, Optional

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
    exercise_id: Optional[int] = None  # None en una plantilla de GymSystem cuyo ejercicio no está en el catálogo
    name: str
    sets: int
    repetitions: str
    rest: int
    available: bool  # False si el ejercicio ya no está en el catálogo (se saltea al aplicar)


class TemplateDay(BaseModel):
    day: str
    exercises: List[TemplateExercise]


class RoutineTemplateResponse(BaseModel):
    """Plantilla de GymSystem (`source="builtin"`, id de texto) o del gimnasio (`source="gym"`, id "gym-<n>")."""
    id: str
    source: Literal["builtin", "gym"]
    template_id: Optional[int] = None  # id numérico de una plantilla del gimnasio (para editarla)
    name: str
    description: str
    level: str
    days_per_week: int
    days: List[TemplateDay]
    editable: bool = False
    author: Optional[str] = None


class TemplateExerciseIn(BaseModel):
    exercise_id: int = Field(..., gt=0)
    day: DiaSemanaEnum
    sets: int = Field(..., ge=1, le=20)
    repetitions: str = Field(..., min_length=1, max_length=20)
    rest: int = Field(..., ge=0, le=900)


class GymTemplateCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    level: Optional[str] = Field(None, max_length=50)
    exercises: List[TemplateExerciseIn] = Field(..., min_length=1, max_length=80)


class GymTemplateUpdate(BaseModel):
    """Parcial; `exercises`, si viene, reemplaza la lista entera."""
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    level: Optional[str] = Field(None, max_length=50)
    exercises: Optional[List[TemplateExerciseIn]] = Field(None, min_length=1, max_length=80)


class TemplateFromRoutine(BaseModel):
    routine_id: int = Field(..., gt=0)
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    level: Optional[str] = Field(None, max_length=50)


class RoutineFromTemplate(BaseModel):
    user_id: int = Field(..., gt=0)
    template_id: str = Field(..., min_length=1, max_length=50)
    date_generated: date
