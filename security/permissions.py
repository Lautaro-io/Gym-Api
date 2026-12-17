"""Guards por rol.

Roles:
- ADMIN: administrador de la plataforma (sin gimnasio). Gestiona gimnasios y sus
  cuentas gym_owner; puede leer todo pero no opera dentro de un gimnasio.
- GYM_OWNER: administra su gimnasio (usuarios, pagos, perfiles, rutinas).
- PROFESOR: empleado de un gimnasio (rutinas y lectura de socios).
- CLIENTE: socio, solo lo propio (/me).

Estos guards solo miran el rol. Que el recurso sea del mismo gimnasio lo valida
el service (ver services/scope.py).
"""
from fastapi import Depends, HTTPException, status

from models.enums import RolEnum
from models.user_model import User
from security.jwt_service import get_current_user, get_current_user_allow_unpaid


def _require_roles(*roles: RolEnum, detail: str):
    def guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.rol not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
        return current_user
    return guard


# Solo la plataforma: CRUD de gimnasios y sus gym_owner.
require_admin = _require_roles(
    RolEnum.ADMIN,
    detail="No tenés permisos. Solo el administrador de la plataforma.",
)

# Escrituras de gestión del gimnasio: usuarios, pagos, perfiles deportivos.
require_gym_owner = _require_roles(
    RolEnum.GYM_OWNER,
    detail="No tenés permisos. Solo el dueño del gimnasio.",
)

# Lecturas de gestión (pagos, estados) + administración de cuentas gym_owner.
require_gym_owner_or_admin = _require_roles(
    RolEnum.GYM_OWNER, RolEnum.ADMIN,
    detail="No tenés permisos. Solo el dueño del gimnasio o el administrador.",
)

# Escrituras de entrenamiento: rutinas y ejercicios de rutina.
require_profesor = _require_roles(
    RolEnum.PROFESOR, RolEnum.GYM_OWNER,
    detail="No tenés permisos. Se requiere rol de Profesor o dueño del gimnasio.",
)

# Lecturas del personal: socios, rutinas, perfiles.
require_staff = _require_roles(
    RolEnum.PROFESOR, RolEnum.GYM_OWNER, RolEnum.ADMIN,
    detail="No tenés permisos. Solo personal del gimnasio.",
)


def require_gym_owner_allow_unpaid(current_user: User = Depends(get_current_user_allow_unpaid)) -> User:
    """gym_owner aunque su gimnasio tenga la prueba vencida (GET /gyms/me)."""
    if current_user.rol != RolEnum.GYM_OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="No tenés permisos. Solo el dueño del gimnasio.")
    return current_user
