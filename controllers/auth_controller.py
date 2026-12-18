import html

from fastapi import APIRouter, BackgroundTasks, Depends, Form
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette import status

from db import get_db
from models import User
from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from schemas.user_schema import (
    ForgotPasswordRequest,
    PasswordChangeResponse,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserPasswordUpdate,
    UserRegister,
    UserResponse,
)
from security.jwt_service import get_current_user
from security.rate_limit import limit_by_email, limit_by_ip
from services.auth_service import AuthService
from services.mail_service import send_mail

router = APIRouter(prefix="/auth", tags=["Auth"])


def _service(db: Session) -> AuthService:
    return AuthService(UserRepository(db), GymRepository(db))


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(limit_by_ip("register", 10, 3600))])
def register(user: UserRegister, db: Session = Depends(get_db)):
    """Auto-registro de socios: requiere el `gym_slug` del gimnasio."""
    return _service(db).register(user)


@router.patch("/password", response_model=PasswordChangeResponse, status_code=status.HTTP_200_OK)
def update_password(data: UserPasswordUpdate, current_user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Cambia la clave propia. Las otras sesiones se cierran; esta sigue con los tokens nuevos de la respuesta."""
    return _service(db).update_password(current_user.id, data.old_password, data.new_password, data.remember)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_by_ip("login", 10, 60))])
def login(form_data: OAuth2PasswordRequestForm = Depends(), remember: bool = Form(False),
          db: Session = Depends(get_db)):
    """Form OAuth2 (`username`=email). Devuelve access token (corto) + refresh token (largo).

    `remember=true` ("Recordarme"): el refresh dura REFRESH_TOKEN_REMEMBER_DAYS (30) y cada refresh lo renueva.
    """
    limit_by_email("login", form_data.username, 10, 900)
    return _service(db).login(form_data.username, form_data.password, remember)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(limit_by_ip("refresh", 30, 60))])
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    """Canjea el refresh token por un par nuevo. El front lo llama cuando el access da 401."""
    return _service(db).refresh(data.refresh_token)


RESET_SENT = {"detail": "Si el email está registrado, te mandamos un link para restablecer la contraseña."}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(limit_by_ip("forgot", 5, 3600))])
def forgot_password(data: ForgotPasswordRequest, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Manda un link (vence en 30 minutos) para elegir una contraseña nueva. Responde igual exista o no el email."""
    limit_by_email("forgot", data.email, 3, 3600)
    found = _service(db).password_reset_link(data.email)
    if found:
        user, link = found
        text = (f"Hola {user.name},\n\nPara elegir una contraseña nueva en GymSystem entrá a este link:\n{link}\n\n"
                "Vence en 30 minutos y sirve una sola vez. Si no lo pediste, ignorá este mail.")
        name = html.escape(user.name)
        body = (f"<p>Hola {name},</p><p>Para elegir una contraseña nueva en GymSystem entrá a este link:</p>"
                f'<p><a href="{html.escape(link)}">Restablecer mi contraseña</a></p>'
                "<p>Vence en 30 minutos y sirve una sola vez. Si no lo pediste, ignorá este mail.</p>")
        background.add_task(send_mail, user.email, "Restablecer tu contraseña de GymSystem", text, body)
    return RESET_SENT


@router.post("/reset-password", status_code=status.HTTP_200_OK,
             dependencies=[Depends(limit_by_ip("reset", 10, 900))])
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Cambia la contraseña con el token del mail. El link deja de servir después de usarlo."""
    _service(db).reset_password(data.token, data.new_password)
    return {"detail": "Contraseña actualizada. Ya podés ingresar."}
