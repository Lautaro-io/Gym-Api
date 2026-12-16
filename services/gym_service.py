from fastapi import HTTPException, status

from models import Gym, User
from models.enums import RolEnum, UserStateEnum
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.gym_schema import GymCreate, GymOwnerUpdate, GymUpdate
from schemas.user_schema import UserCreate
from services.auth_service import build_user, ensure_unique_user_data


class GymService:
    def __init__(self, gym_repository: GymRepository, user_repository: UserRepository | None = None):
        self.gym_repository = gym_repository
        self.user_repository = user_repository

    def get_gym(self, gym_id: int) -> Gym:
        gym = self.gym_repository.get_by_id(gym_id)
        if not gym:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gimnasio no encontrado")
        return gym

    def get_public_gym(self, slug: str) -> Gym:
        gym = self.gym_repository.get_by_slug(slug)
        if not gym or not gym.active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gimnasio no encontrado")
        return gym

    def get_all_gyms(self) -> list[Gym]:
        return self.gym_repository.get_all()

    def get_my_gym(self, current_user: User) -> Gym:
        if current_user.gym_id is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pertenecés a un gimnasio")
        return self.get_gym(current_user.gym_id)

    def create_gym(self, data: GymCreate) -> Gym:
        self._ensure_slug_free(data.slug)
        return self.gym_repository.create(Gym(**data.model_dump(), active=True))

    def update_gym(self, gym_id: int, data: GymUpdate | GymOwnerUpdate) -> Gym:
        gym = self.get_gym(gym_id)
        changes = data.model_dump(exclude_unset=True)
        if "name" in changes and changes["name"] is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El campo name no puede ser null")
        if changes.get("slug") is None:
            changes.pop("slug", None)
        elif changes["slug"] != gym.slug:
            self._ensure_slug_free(changes["slug"])
        if changes.get("active") is None:
            changes.pop("active", None)
        for campo, valor in changes.items():
            setattr(gym, campo, valor)
        return self.gym_repository.update(gym)

    def deactivate_gym(self, gym_id: int) -> None:
        """Baja lógica: el gimnasio queda suspendido y sus usuarios no pueden entrar."""
        gym = self.get_gym(gym_id)
        gym.active = False
        self.gym_repository.update(gym)

    def create_gym_owner(self, gym_id: int, data: UserCreate) -> User:
        gym = self.get_gym(gym_id)
        ensure_unique_user_data(self.user_repository, data)
        owner = build_user(data, RolEnum.GYM_OWNER, UserStateEnum.ACTIVO, gym.id)
        return self.user_repository.create(owner)

    def _ensure_slug_free(self, slug: str) -> None:
        if self.gym_repository.get_by_slug(slug):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un gimnasio con ese slug")
