from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import User
from models.enums import RolEnum, UserStateEnum


class UserRepository:

    def __init__(self, db : Session):
        self.db = db

    def get_by_email(self, email: str) -> User | None:
        return self.db.query(User).filter(User.email == email).first()

    def get_by_dni(self, dni: str) -> User | None:
        return self.db.query(User).filter(User.dni == dni).first()

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.query(User).filter(User.id == user_id).first()


    def get_by_phone(self, phone: str) -> User | None:
        return self.db.query(User).filter(User.phone == phone).first()


    def get_all(self, gym_id: int | None = None) -> list[User]:
        return self.search(gym_id)[0]

    def search(self, gym_id: int | None = None, rol: RolEnum | None = None, state: UserStateEnum | None = None,
               q: str | None = None, limit: int | None = None, offset: int = 0,
               roles: tuple[RolEnum, ...] | None = None) -> tuple[list[User], int]:
        """Usuarios filtrados, más nuevos primero. Devuelve (página, total sin paginar)."""
        query = self.db.query(User)
        if gym_id is not None:
            query = query.filter(User.gym_id == gym_id)
        if rol is not None:
            query = query.filter(User.rol == rol)
        if state is not None:
            query = query.filter(User.state == state)
        if roles is not None:
            query = query.filter(User.rol.in_(roles))
        if q:
            like = f"%{q.strip()}%"
            query = query.filter(or_(User.name.ilike(like), User.lastname.ilike(like),
                                     User.email.ilike(like), User.dni.ilike(like)))
        total = query.count()
        query = query.order_by(User.id.desc()).offset(offset)
        if limit is not None:
            query = query.limit(limit)
        return query.all(), total

    def update(self, user: User) -> User:
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        self.db.delete(user)
        self.db.commit()

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user