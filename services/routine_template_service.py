from fastapi import HTTPException

from models import Routine, RoutineExercise, RoutineTemplate, RoutineTemplateExercise, User
from models.enums import RolEnum
from repositories.exercise_repository import ExerciseRepository
from repositories.routine_exercise_repository import RoutineExerciseRepository
from repositories.routine_template_repository import RoutineTemplateRepository
from schemas.routine_schema import (
    GymTemplateCreate,
    GymTemplateUpdate,
    RoutineCreate,
    RoutineFromTemplate,
    TemplateExerciseIn,
    TemplateFromRoutine,
)
from services.routine_service import RoutineService
from services.routine_templates import TEMPLATES, TEMPLATES_BY_ID

GYM_PREFIX = "gym-"


class RoutineTemplateService:
    """Plantillas de rutina: las de GymSystem (en código, iguales para todos) y las propias de cada gimnasio.

    Las del gimnasio las ve todo su personal; el dueño edita cualquiera, el profesor solo las suyas.
    """

    def __init__(self, routine_service: RoutineService, exercise_repository: ExerciseRepository,
                 routine_exercise_repository: RoutineExerciseRepository,
                 template_repository: RoutineTemplateRepository):
        self.routine_service = routine_service
        self.exercise_repository = exercise_repository
        self.routine_exercise_repository = routine_exercise_repository
        self.template_repository = template_repository

    # ---------- lectura ----------

    def _catalog(self, templates: list[dict]):
        names = list({name for t in templates for rows in t["days"].values() for (name, *_) in rows})
        return self.exercise_repository.get_by_names(names)

    def _builtin_view(self, catalog) -> list[dict]:
        result = []
        for t in TEMPLATES:
            days = []
            for day, rows in t["days"].items():
                items = []
                for (n, s, r, rest) in rows:
                    ex = catalog.get(n.lower())
                    items.append({"exercise_id": ex.id if ex else None, "name": n, "sets": s, "repetitions": r,
                                  "rest": rest, "available": ex is not None})
                days.append({"day": day.value, "exercises": items})
            result.append({"id": t["id"], "source": "builtin", "name": t["name"], "description": t["description"],
                           "level": t["level"], "days_per_week": len(t["days"]), "days": days})
        return result

    @staticmethod
    def _can_edit(template: RoutineTemplate, user: User) -> bool:
        return user.rol == RolEnum.GYM_OWNER or template.created_by == user.id

    def _gym_view(self, template: RoutineTemplate, user: User) -> dict:
        days: dict[str, list] = {}
        for row in sorted(template.exercises, key=lambda r: (r.day, r.position)):
            days.setdefault(row.day, []).append({
                "exercise_id": row.exercise_id, "name": row.exercise.name, "sets": row.sets,
                "repetitions": row.repetitions, "rest": row.rest, "available": True,
            })
        order = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
        author = template.author
        return {
            "id": f"{GYM_PREFIX}{template.id}", "source": "gym", "template_id": template.id, "name": template.name,
            "description": template.description or "", "level": template.level or "",
            "days_per_week": len(days), "days": [{"day": d, "exercises": days[d]} for d in order if d in days],
            "editable": self._can_edit(template, user),
            "author": f"{author.name} {author.lastname}" if author else None,
        }

    def list_templates(self, current_user: User) -> list[dict]:
        """Primero las del gimnasio, después las de GymSystem."""
        own = [self._gym_view(t, current_user) for t in self.template_repository.list_by_gym(current_user.gym_id)]
        return own + self._builtin_view(self._catalog(TEMPLATES))

    def _get_gym_template(self, template_id: int, current_user: User) -> RoutineTemplate:
        template = self.template_repository.get_by_id(template_id)
        if not template or template.gym_id != current_user.gym_id:
            raise HTTPException(status_code=404, detail="Plantilla no encontrada")
        return template

    def get_template(self, template_id: int, current_user: User) -> dict:
        return self._gym_view(self._get_gym_template(template_id, current_user), current_user)

    # ---------- alta, edición y baja (plantillas del gimnasio) ----------

    def _rows(self, items: list[TemplateExerciseIn]) -> list[RoutineTemplateExercise]:
        """Renglones con su posición por día, en el orden recibido. 422 si un ejercicio no existe."""
        ids = {i.exercise_id for i in items}
        found = {e.id for e in self.exercise_repository.get_by_ids(list(ids))}
        missing = ids - found
        if missing:
            raise HTTPException(status_code=422, detail=f"Ejercicios inexistentes: {sorted(missing)}")
        positions: dict[str, int] = {}
        rows = []
        for item in items:
            day = item.day.value
            positions[day] = positions.get(day, 0) + 1
            rows.append(RoutineTemplateExercise(exercise_id=item.exercise_id, day=day, sets=item.sets,
                                                repetitions=item.repetitions, rest=item.rest,
                                                position=positions[day]))
        return rows

    def create_template(self, data: GymTemplateCreate, current_user: User) -> dict:
        template = RoutineTemplate(gym_id=current_user.gym_id, created_by=current_user.id, name=data.name.strip(),
                                   description=data.description, level=data.level)
        template.exercises = self._rows(data.exercises)
        template = self.template_repository.create(template)
        return self.get_template(template.id, current_user)

    def update_template(self, template_id: int, data: GymTemplateUpdate, current_user: User) -> dict:
        template = self._get_gym_template(template_id, current_user)
        if not self._can_edit(template, current_user):
            raise HTTPException(status_code=403, detail="Solo el dueño o quien la creó puede editar esta plantilla")
        fields = data.model_dump(exclude_unset=True, exclude={"exercises"})
        for field, value in fields.items():
            setattr(template, field, value.strip() if field == "name" and value else value)
        if data.exercises is not None:
            template.exercises = self._rows(data.exercises)
        self.template_repository.update(template)
        return self.get_template(template.id, current_user)

    def delete_template(self, template_id: int, current_user: User) -> None:
        template = self._get_gym_template(template_id, current_user)
        if not self._can_edit(template, current_user):
            raise HTTPException(status_code=403, detail="Solo el dueño o quien la creó puede borrar esta plantilla")
        self.template_repository.delete(template)

    def template_from_routine(self, data: TemplateFromRoutine, current_user: User) -> dict:
        """"Guardar como plantilla": copia los ejercicios de una rutina del gimnasio."""
        routine = self.routine_service._get_routine_for_write(data.routine_id, current_user)
        exercises = sorted(routine.exercises, key=lambda r: (r.day, r.position))
        if not exercises:
            raise HTTPException(status_code=422, detail="La rutina no tiene ejercicios para guardar")
        template = RoutineTemplate(gym_id=current_user.gym_id, created_by=current_user.id, name=data.name.strip(),
                                   description=data.description, level=data.level)
        template.exercises = [
            RoutineTemplateExercise(exercise_id=r.exercise_id, day=r.day if isinstance(r.day, str) else r.day.value,
                                    sets=r.sets, repetitions=r.repetitions, rest=r.rest, position=r.position)
            for r in exercises
        ]
        template = self.template_repository.create(template)
        return self.get_template(template.id, current_user)

    # ---------- aplicar una plantilla a un socio ----------

    def create_from_template(self, data: RoutineFromTemplate, current_user: User) -> Routine:
        if data.template_id.startswith(GYM_PREFIX):
            try:
                template_id = int(data.template_id[len(GYM_PREFIX):])
            except ValueError:
                raise HTTPException(status_code=404, detail="Plantilla no encontrada")
            gym_template = self._get_gym_template(template_id, current_user)
            rows_src = [(r.day, r.exercise_id, r.sets, r.repetitions, r.rest, r.position) for r in gym_template.exercises]
        else:
            template = TEMPLATES_BY_ID.get(data.template_id)
            if not template:
                raise HTTPException(status_code=404, detail="Plantilla no encontrada")
            catalog = self._catalog([template])
            rows_src = []
            for day, exercises in template["days"].items():
                position = 1
                for (name, sets, reps, rest) in exercises:
                    exercise = catalog.get(name.lower())
                    if exercise:
                        rows_src.append((day.value, exercise.id, sets, reps, rest, position))
                        position += 1
        # Mismas reglas que una rutina vacía: socio del gimnasio y con perfil deportivo.
        routine = self.routine_service.create_routine(
            RoutineCreate(user_id=data.user_id, date_generated=data.date_generated), current_user)
        self.routine_exercise_repository.add_many([
            RoutineExercise(routine_id=routine.id, exercise_id=ex_id, day=day, sets=sets, repetitions=reps,
                            position=pos, rest=rest)
            for (day, ex_id, sets, reps, rest, pos) in rows_src
        ])
        return self.routine_service.get_routine(routine.id, current_user)
