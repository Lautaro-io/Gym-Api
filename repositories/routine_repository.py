from sqlalchemy.orm import Session, selectinload

from models import Routine, RoutineExercise, User


class RoutineRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_new_routine(self, routine_create: Routine) -> Routine:
        self.db.add(routine_create)
        self.db.commit()
        self.db.refresh(routine_create)
        return routine_create

    def get_all_routines(self, gym_id: int | None = None) -> list[Routine]:
        query = self.db.query(Routine).options(
            selectinload(Routine.exercises).selectinload(RoutineExercise.exercise)
        )
        if gym_id is not None:
            query = query.join(User, Routine.user_id == User.id).filter(User.gym_id == gym_id)
        return query.all()

    def get_by_id(self, routine_id: int) -> Routine | None:
        return (
            self.db.query(Routine)
            .options(selectinload(Routine.exercises).selectinload(RoutineExercise.exercise))
            .filter(Routine.id == routine_id)
            .first()
        )

    def get_by_user(self, user_id: int) -> list[Routine]:
        return (
            self.db.query(Routine)
            .options(selectinload(Routine.exercises).selectinload(RoutineExercise.exercise))
            .filter(Routine.user_id == user_id)
            .all()
        )

    def update_routine(self, routine: Routine) -> Routine:
        self.db.commit()
        self.db.refresh(routine)
        return routine

    def delete_routine(self, routine: Routine) -> None:
        self.db.delete(routine)
        self.db.commit()
