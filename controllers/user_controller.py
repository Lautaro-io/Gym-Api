from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from models.enums import RolEnum, UserStateEnum
from repositories.payment_repository import PaymentRepository
from repositories.user_repository import UserRepository
from schemas.user_schema import UserPasswordReset, UserResponse, UserRolUpdate, UserStaffCreate, UserUpdate
from security.jwt_service import get_current_user, get_current_user_allow_unpaid
from security.permissions import require_gym_owner, require_gym_owner_or_admin, require_staff
from services.spreadsheet import MAX_BYTES, template_xlsx
from services.user_import_service import UserImportService
from services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user_allow_unpaid)):
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(user_update: UserUpdate,
              current_user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).update_user(current_user.id, user_update)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(data: UserStaffCreate, current_user: User = Depends(require_gym_owner),
                db: Session = Depends(get_db)) -> UserResponse:
    """El gym_owner da de alta un profesor o cliente en su gimnasio."""
    return UserService(UserRepository(db)).create_gym_user(current_user, data)


@router.get("/import/template")
def import_template(current_user: User = Depends(require_gym_owner)) -> Response:
    """Planilla modelo (.xlsx) para importar socios."""
    return Response(content=template_xlsx(), headers={"Content-Disposition": 'attachment; filename="socios-gymsystem.xlsx"'},
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.post("/import")
async def import_members(file: UploadFile = File(...), current_user: User = Depends(require_gym_owner),
                         db: Session = Depends(get_db)) -> dict:
    """Alta masiva de socios desde Excel (.xlsx) o CSV, hasta 300 por archivo.

    Columnas: Nombre, Apellido, DNI, Email (obligatorias), Teléfono, Monto cuota y Vence (opcionales; con
    monto y vencimiento se registra el pago). Quedan habilitados, con contraseña inicial "Gym" + DNI.
    Las filas con errores o datos repetidos se saltean y vuelven en `skipped`.
    """
    # Un byte más que el máximo: alcanza para que read_rows responda 413 sin cargar un archivo enorme.
    content = await file.read(MAX_BYTES + 1)
    service = UserImportService(UserRepository(db), PaymentRepository(db))
    return service.import_members(current_user, file.filename or "", content)


@router.get("", response_model=list[UserResponse])
def get_users(response: Response, gym_id: int | None = None, rol: RolEnum | None = None,
              state: UserStateEnum | None = None, q: str | None = Query(None, max_length=100),
              limit: int | None = Query(None, ge=1, le=200), offset: int = Query(0, ge=0),
              current_user: User = Depends(require_staff),
              db: Session = Depends(get_db)) -> list[UserResponse]:
    """Personal: usuarios de su gimnasio. Admin: todos, o los de `?gym_id=`.

    Filtros opcionales `rol`, `state` y `q` (nombre, apellido, email o DNI); `limit`/`offset` paginan
    y el header `X-Total-Count` trae el total sin paginar.
    """
    users, total = UserService(UserRepository(db)).search_users(current_user, gym_id, rol, state, q, limit, offset)
    response.headers["X-Total-Count"] = str(total)
    return users


@router.get("/{id}", response_model=UserResponse)
def get_user(id: int, current_user: User = Depends(require_staff), db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).get_user(id, current_user)


@router.patch("/{id}", response_model=UserResponse)
def update_user(id: int, user_update: UserUpdate, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).update_user(id, user_update, current_user)


@router.patch("/{id}/habilitar", response_model=UserResponse)
def enable_user(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> UserResponse:
    return UserService(UserRepository(db)).enable_user(current_user, id)


@router.patch("/{id}/password", response_model=UserResponse)
def reset_user_password(id: int, data: UserPasswordReset, current_user: User = Depends(require_gym_owner_or_admin),
                        db: Session = Depends(get_db)) -> UserResponse:
    """Clave nueva para quien la olvidó: el admin a los dueños, el dueño a sus socios y profesores."""
    return UserService(UserRepository(db)).reset_password(current_user, id, data)


@router.patch("/{id}/rol", response_model=UserResponse)
def update_user_rol(id: int, rol_update: UserRolUpdate, current_user: User = Depends(require_gym_owner),
                    db: Session = Depends(get_db)) -> UserResponse:
    """Solo profesor <-> cliente dentro del gimnasio. Los gym_owner se crean en /gyms/{id}/owner."""
    return UserService(UserRepository(db)).update_user_rol(current_user, id, rol_update)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(id: int, current_user: User = Depends(require_gym_owner_or_admin),
                db: Session = Depends(get_db)) -> None:
    UserService(UserRepository(db)).delete_user(current_user, id)
