from fastapi import HTTPException

from models import Routine, RoutineExercise, User
from repositories.exercise_repository import ExerciseRepository
from repositories.routine_exercise_repository import RoutineExerciseRepository
from schemas.routine_schema import RoutineCreate, RoutineFromTemplate
from services.routine_service import RoutineService
from services.routine_templates import TEMPLATES, TEMPLATES_BY_ID


class RoutineTemplateService:
    """Lista las plantillas y crea la rutina de un socio a partir de una."""

    def __init__(self, routine_service: RoutineService, exercise_repository: ExerciseRepository,
                 routine_exercise_repository: RoutineExerciseRepository):
        self.routine_service = routine_service
        self.exercise_repository = exercise_repository
        self.routine_exercise_repository = routine_exercise_repository

    def _catalog(self, templates: list[dict]):
        names = list({name for t in templates for rows in t["days"].values() for (name, *_) in rows})
        return self.exercise_repository.get_by_names(names)

    def list_templates(self) -> list[dict]:
        catalog = self._catalog(TEMPLATES)
        return [
            {
                "id": t["id"], "name": t["name"], "description": t["description"], "level": t["level"],
                "days_per_week": len(t["days"]),
                "days": [
                    {"day": day.value, "exercises": [
                        {"name": n, "sets": s, "repetitions": r, "rest": rest, "available": n.lower() in catalog}
                        for (n, s, r, rest) in rows
                    ]}
                    for day, rows in t["days"].items()
                ],
            }
            for t in TEMPLATES
        ]

    def create_from_template(self, data: RoutineFromTemplate, current_user: User) -> Routine:
        template = TEMPLATES_BY_ID.get(data.template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Plantilla no encontrada")
        # Mismas reglas que una rutina vacía: socio del gimnasio y con perfil deportivo.
        routine = self.routine_service.create_routine(
            RoutineCreate(user_id=data.user_id, date_generated=data.date_generated), current_user)
        catalog = self._catalog([template])
        rows = []
        for day, exercises in template["days"].items():
            position = 1
            for (name, sets, reps, rest) in exercises:
                exercise = catalog.get(name.lower())
                if not exercise:
                    continue
                rows.append(RoutineExercise(routine_id=routine.id, exercise_id=exercise.id, day=day.value,
                                            sets=sets, repetitions=reps, position=position, rest=rest))
                position += 1
        self.routine_exercise_repository.add_many(rows)
        return self.routine_service.get_routine(routine.id, current_user)
