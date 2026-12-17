from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.exercise_repository import ExerciseRepository
from repositories.routine_exercise_repository import RoutineExerciseRepository
from repositories.routine_repository import RoutineRepository
from repositories.sport_profile_repository import SportProfileRepository
from repositories.user_repository import UserRepository
from schemas.routine_schema import (
    RoutineCreate,
    RoutineDetailResponse,
    RoutineFromTemplate,
    RoutineResponse,
    RoutineTemplateResponse,
    RoutineUpdate,
)
from security.jwt_service import get_current_user
from security.permissions import require_profesor, require_staff
from services.routine_service import RoutineService
from services.routine_template_service import RoutineTemplateService

router = APIRouter(prefix="/routines", tags=["Routines"])


@router.post("", response_model=RoutineResponse, status_code=status.HTTP_201_CREATED)
def create_routine(
    routine_data: RoutineCreate,
    current_user: User = Depends(require_profesor),
    db: Session = Depends(get_db),
) -> RoutineResponse:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return routine_service.create_routine(routine_data, current_user)


@router.get("", response_model=list[RoutineResponse])
def get_routines(
    gym_id: int | None = None,
    current_user: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[RoutineResponse]:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return routine_service.get_all_routines(current_user, gym_id)


def _templates(db: Session) -> RoutineTemplateService:
    routines = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return RoutineTemplateService(routines, ExerciseRepository(db), RoutineExerciseRepository(db))


@router.get("/templates", response_model=list[RoutineTemplateResponse])
def list_templates(current_user: User = Depends(require_profesor), db: Session = Depends(get_db)):
    """Plantillas de rutina listas para asignar (profesor y dueño)."""
    return _templates(db).list_templates()


@router.post("/from-template", response_model=RoutineDetailResponse, status_code=status.HTTP_201_CREATED)
def create_from_template(data: RoutineFromTemplate, current_user: User = Depends(require_profesor),
                         db: Session = Depends(get_db)):
    """Crea la rutina del socio con todos los ejercicios de la plantilla (los que falten en el catálogo se saltean)."""
    return _templates(db).create_from_template(data, current_user)


@router.get("/me", response_model=list[RoutineDetailResponse])
def get_my_routines(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoutineDetailResponse]:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return routine_service.get_routines_by_user(current_user.id)


@router.get("/{id}", response_model=RoutineDetailResponse)
def get_routine(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoutineDetailResponse:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return routine_service.get_routine(id, current_user)


@router.patch("/{id}", response_model=RoutineResponse)
def update_routine(
    id: int,
    routine_data: RoutineUpdate,
    current_user: User = Depends(require_profesor),
    db: Session = Depends(get_db),
) -> RoutineResponse:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    return routine_service.update_routine(id, routine_data, current_user)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_routine(
    id: int,
    current_user: User = Depends(require_profesor),
    db: Session = Depends(get_db),
) -> None:
    routine_service = RoutineService(RoutineRepository(db), UserRepository(db), SportProfileRepository(db))
    routine_service.delete_routine(id, current_user)
