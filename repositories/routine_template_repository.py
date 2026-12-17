from sqlalchemy.orm import Session, selectinload

from models import RoutineTemplate, RoutineTemplateExercise


class RoutineTemplateRepository:
    def __init__(self, db: Session):
        self.db = db

    def _query(self):
        return self.db.query(RoutineTemplate).options(
            selectinload(RoutineTemplate.exercises).selectinload(RoutineTemplateExercise.exercise),
            selectinload(RoutineTemplate.author),
        )

    def get_by_id(self, template_id: int) -> RoutineTemplate | None:
        return self._query().filter(RoutineTemplate.id == template_id).first()

    def list_by_gym(self, gym_id: int) -> list[RoutineTemplate]:
        return self._query().filter(RoutineTemplate.gym_id == gym_id).order_by(RoutineTemplate.name).all()

    def create(self, template: RoutineTemplate) -> RoutineTemplate:
        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)
        return template

    def update(self, template: RoutineTemplate) -> RoutineTemplate:
        self.db.commit()
        self.db.refresh(template)
        return template

    def delete(self, template: RoutineTemplate) -> None:
        self.db.delete(template)
        self.db.commit()
