from fastapi import HTTPException

from models import User
from models.enums import RolEnum, UserStateEnum
from repositories.user_repository import UserRepository
from schemas.user_schema import UserPasswordReset, UserRolUpdate, UserStaffCreate, UserUpdate
from services.password_service import hash_password
from services.auth_service import build_user, ensure_unique_user_data
from services.scope import ADMIN_VISIBLE_ROLES, ensure_same_gym, gym_filter, is_platform_admin

# Roles que el gym_owner puede asignar / administrar dentro de su gimnasio.
GYM_MANAGED_ROLES = (RolEnum.PROFESOR, RolEnum.CLIENTE)


class UserService:
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository

    # --- Lecturas ---

    def get_user(self, user_id: int, current_user: User | None = None) -> User:
        user = self.user_repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if current_user is not None:
            ensure_same_gym(current_user, user)
        return user

    def get_all_users(self, current_user: User, gym_id: int | None = None) -> list[User]:
        return self.user_repository.get_all(gym_filter(current_user, gym_id))

    def search_users(self, current_user: User, gym_id: int | None = None, rol: RolEnum | None = None,
                     state: UserStateEnum | None = None, q: str | None = None,
                     limit: int | None = None, offset: int = 0) -> tuple[list[User], int]:
        roles = None
        if is_platform_admin(current_user):
            # El admin no ve socios ni profesores: solo las cuentas de los gimnasios.
            if rol is not None and rol not in ADMIN_VISIBLE_ROLES:
                return [], 0
            roles = ADMIN_VISIBLE_ROLES
        return self.user_repository.search(gym_filter(current_user, gym_id), rol, state, q, limit, offset, roles)

    # --- Altas ---

    def create_gym_user(self, current_user: User, data: UserStaffCreate) -> User:
        """El gym_owner da de alta un profesor o cliente en su gimnasio.

        El cliente queda pendiente (igual que el auto-registro: falta la ficha de salud);
        el profesor queda habilitado.
        """
        ensure_unique_user_data(self.user_repository, data)
        state = (UserStateEnum.HABILITADO_ENTRENAR if data.rol == RolEnum.PROFESOR
                 else UserStateEnum.PENDIENTE_HABILITACION)
        user = build_user(data, data.rol, state, current_user.gym_id)
        return self.user_repository.create(user)

    # --- Escrituras sobre otro usuario ---

    def get_manageable_user(self, current_user: User, user_id: int) -> User:
        """Usuario que `current_user` puede editar, habilitar o dar de baja.

        - admin de plataforma: solo cuentas gym_owner (no opera dentro del gimnasio).
        - gym_owner: profesores y clientes de su gimnasio.
        """
        user = self.get_user(user_id, current_user)
        if is_platform_admin(current_user):
            if user.rol != RolEnum.GYM_OWNER:
                raise HTTPException(status_code=403,
                                    detail="El administrador de la plataforma solo gestiona cuentas gym_owner")
        elif user.rol not in GYM_MANAGED_ROLES:
            raise HTTPException(status_code=403, detail="Solo podés gestionar profesores y clientes de tu gimnasio")
        return user

    def reset_password(self, current_user: User, user_id: int, data: UserPasswordReset) -> User:
        """Cambia la clave de alguien que la olvidó: mismas reglas que editar (admin → dueños, dueño → su gente)."""
        if user_id == current_user.id:
            raise HTTPException(status_code=400, detail="Tu propia clave se cambia desde Mi cuenta")
        user = self.get_manageable_user(current_user, user_id)
        user.hashed_password = hash_password(data.new_password)
        return self.user_repository.update(user)

    def update_user_rol(self, current_user: User, user_id: int, rol_update: UserRolUpdate) -> User:
        if user_id == current_user.id:
            raise HTTPException(status_code=400, detail="No puedes cambiar tu propio rol")
        if rol_update.rol not in GYM_MANAGED_ROLES:
            raise HTTPException(status_code=403, detail="Solo podés asignar los roles profesor o cliente")
        user = self.get_manageable_user(current_user, user_id)
        user.rol = rol_update.rol
        return self.user_repository.update(user)

    def update_user(self, user_id: int, data: UserUpdate, current_user: User | None = None) -> User:
        """Sin current_user = el propio usuario (PATCH /users/me)."""
        if current_user is not None:
            user = self.get_manageable_user(current_user, user_id)
        else:
            user = self.get_user(user_id)

        changes = data.model_dump(exclude_unset=True)

        for campo in ("email", "name", "lastname", "dni"):
            if campo in changes and changes[campo] is None:
                raise HTTPException(status_code=400, detail=f"El campo {campo} no puede ser null")

        if "email" in changes and changes["email"] != user.email:
            existing = self.user_repository.get_by_email(changes["email"])
            if existing and existing.id != user.id:
                raise HTTPException(status_code=409, detail="Ya existe un usuario con ese email")

        if "dni" in changes and changes["dni"] != user.dni:
            existing = self.user_repository.get_by_dni(changes["dni"])
            if existing and existing.id != user.id:
                raise HTTPException(status_code=409, detail="Ya existe un usuario con ese DNI")

        if changes.get("phone") is not None and changes["phone"] != user.phone:
            existing = self.user_repository.get_by_phone(changes["phone"])
            if existing and existing.id != user.id:
                raise HTTPException(status_code=409, detail="Ya existe un usuario con ese teléfono")

        for campo, valor in changes.items():
            setattr(user, campo, valor)

        return self.user_repository.update(user)

    def enable_user(self, current_user: User, user_id: int) -> User:
        user = self.get_manageable_user(current_user, user_id)
        user.state = UserStateEnum.ACTIVO if user.rol == RolEnum.GYM_OWNER else UserStateEnum.HABILITADO_ENTRENAR
        return self.user_repository.update(user)

    def delete_user(self, current_user: User, user_id: int) -> None:
        if user_id == current_user.id:
            raise HTTPException(status_code=400, detail="No podés darte de baja a vos mismo")
        user = self.get_manageable_user(current_user, user_id)
        user.state = UserStateEnum.INACTIVO
        self.user_repository.update(user)
