"""Reglas de alcance por gimnasio, compartidas por los services.

- El admin de plataforma (gym_id NULL) ve todos los gimnasios.
- El resto solo ve lo de su propio gimnasio.
- Un recurso de otro gimnasio responde 404 (no 403) para no revelar que existe.
"""
from fastapi import HTTPException, status

from models import User
from models.enums import RolEnum

STAFF_ROLES = (RolEnum.PROFESOR, RolEnum.GYM_OWNER, RolEnum.ADMIN)
# Lo que el admin de plataforma puede ver de las personas: solo las cuentas de los gimnasios.
# Socios y profesores (y sus pagos, rutinas y perfiles) son datos de cada gimnasio.
ADMIN_VISIBLE_ROLES = (RolEnum.ADMIN, RolEnum.GYM_OWNER)


def is_platform_admin(user: User) -> bool:
    return user.rol == RolEnum.ADMIN


def gym_filter(current_user: User, requested_gym_id: int | None = None) -> int | None:
    """gym_id con el que filtrar un listado. None = sin filtro (solo el admin).

    El admin puede pedir un gimnasio puntual (?gym_id=); el resto siempre ve el suyo.
    """
    if is_platform_admin(current_user):
        return requested_gym_id
    return current_user.gym_id


def same_gym(current_user: User, target_user: User | None) -> bool:
    if target_user is None:
        return False
    if is_platform_admin(current_user):
        return target_user.rol in ADMIN_VISIBLE_ROLES
    return target_user.gym_id is not None and target_user.gym_id == current_user.gym_id


def ensure_same_gym(current_user: User, target_user: User | None, detail: str = "User not found") -> None:
    if not same_gym(current_user, target_user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def ensure_owner_or_staff(current_user: User, owner: User, detail: str) -> None:
    """Para recursos de un socio (rutinas): el dueño, o personal del mismo gimnasio."""
    if owner.id == current_user.id:
        return
    if current_user.rol not in STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
    ensure_same_gym(current_user, owner, detail="Routine not found")
