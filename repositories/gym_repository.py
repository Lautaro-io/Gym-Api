from sqlalchemy.orm import Session

from models import Gym, User


class GymRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, gym_id: int) -> Gym | None:
        return self.db.query(Gym).filter(Gym.id == gym_id).first()

    def get_by_slug(self, slug: str) -> Gym | None:
        return self.db.query(Gym).filter(Gym.slug == slug).first()

    def get_all(self) -> list[Gym]:
        return self.db.query(Gym).order_by(Gym.id).all()

    def create(self, gym: Gym) -> Gym:
        self.db.add(gym)
        self.db.commit()
        self.db.refresh(gym)
        return gym

    def update(self, gym: Gym) -> Gym:
        self.db.commit()
        self.db.refresh(gym)
        return gym

    def create_with_owner(self, gym: Gym, owner: User) -> Gym:
        """Gimnasio + su gym_owner en un solo commit (si algo falla, no queda nada a medias)."""
        try:
            self.db.add(gym)
            self.db.flush()
            owner.gym_id = gym.id
            self.db.add(owner)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(gym)
        self.db.refresh(owner)
        return gym
