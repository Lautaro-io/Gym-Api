from fastapi import HTTPException

from models import Routine, User
from repositories.routine_repository import RoutineRepository
from repositories.sport_profile_repository import SportProfileRepository
from repositories.user_repository import UserRepository
from schemas.routine_schema import RoutineCreate, RoutineUpdate
from services.scope import ensure_owner_or_staff, ensure_same_gym, gym_filter


class RoutineService:
    def __init__(self, routine_repository: RoutineRepository, user_repository: UserRepository,
                 sport_profile_repository: SportProfileRepository):
        self.routine_repository = routine_repository
        self.user_repository = user_repository
        self.sport_profile_repository = sport_profile_repository

    def get_routine(self, routine_id: int, current_user: User) -> Routine:
        """Lectura: el socio dueño de la rutina, o personal de su mismo gimnasio."""
        routine = self.routine_repository.get_by_id(routine_id)
        if not routine:
            raise HTTPException(status_code=404, detail="Routine not found")
        ensure_owner_or_staff(current_user, routine.user, detail="No tenés permisos para ver esta rutina")
        return routine

    def _get_routine_for_write(self, routine_id: int, current_user: User) -> Routine:
        routine = self.routine_repository.get_by_id(routine_id)
        if not routine:
            raise HTTPException(status_code=404, detail="Routine not found")
        ensure_same_gym(current_user, routine.user, detail="Routine not found")
        return routine

    def get_routines_by_user(self, user_id: int) -> list[Routine]:
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return self.routine_repository.get_by_user(user_id)

    def get_all_routines(self, current_user: User, gym_id: int | None = None) -> list[Routine]:
        return self.routine_repository.get_all_routines(gym_filter(current_user, gym_id))

    def create_routine(self, routine_data: RoutineCreate, current_user: User) -> Routine:
        user = self.user_repository.get_by_id(routine_data.user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        ensure_same_gym(current_user, user)
        if not self.sport_profile_repository.get_by_user(user.id):
            raise HTTPException(status_code=409, detail="El usuario no tiene un perfil deportivo")
        routine = Routine(**routine_data.model_dump())
        return self.routine_repository.create_new_routine(routine)

    def update_routine(self, routine_id: int, routine_data: RoutineUpdate, current_user: User) -> Routine:
        routine = self._get_routine_for_write(routine_id, current_user)
        for campo, valor in routine_data.model_dump(exclude_unset=True).items():
            setattr(routine, campo, valor)
        return self.routine_repository.update_routine(routine)

    def delete_routine(self, routine_id: int, current_user: User) -> None:
        routine = self._get_routine_for_write(routine_id, current_user)
        self.routine_repository.delete_routine(routine)
