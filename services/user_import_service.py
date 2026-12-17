import datetime as dt
import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from models import Payment, User
from models.enums import MetodoPagoEnum, RolEnum, UserStateEnum
from repositories.payment_repository import PaymentRepository
from repositories.user_repository import UserRepository
from schemas.user_schema import UserCreate
from services.auth_service import build_user
from services.spreadsheet import parse_date, read_rows

# Contraseña inicial de cada socio importado: "Gym" + DNI (8+ caracteres, como pide el cambio de clave).
INITIAL_PASSWORD_PREFIX = "Gym"

_FIELD_NAMES = {"email": "Email", "name": "Nombre", "lastname": "Apellido", "dni": "DNI", "phone": "Teléfono",
                "password": "DNI"}


def _validation_message(err: ValidationError) -> str:
    first = err.errors()[0]
    field = _FIELD_NAMES.get(str(first["loc"][0]), str(first["loc"][0]))
    ctx = first.get("ctx") or {}
    if first["type"] == "string_too_short":
        return f"{field}: al menos {ctx.get('min_length')} caracteres"
    if first["type"] == "string_too_long":
        return f"{field}: como mucho {ctx.get('max_length')} caracteres"
    if field == "Email":
        return "Email: no es un email válido"
    return f"{field}: {first['msg']}"


class UserImportService:
    """Alta masiva de socios desde una planilla del gimnasio (Excel o CSV)."""

    def __init__(self, user_repository: UserRepository, payment_repository: PaymentRepository):
        self.user_repository = user_repository
        self.payment_repository = payment_repository

    def import_members(self, current_user: User, filename: str, content: bytes) -> dict:
        rows = read_rows(filename, content)
        created, payments, skipped = 0, 0, []
        seen: set[str] = set()
        for row in rows:
            n = row["_row"]
            dni = str(row.get("dni") or "").replace(".", "").replace(" ", "")
            phone = str(row.get("phone") or "").replace(" ", "").replace("-", "")
            data = {
                "name": str(row.get("name") or ""), "lastname": str(row.get("lastname") or ""), "dni": dni,
                "email": str(row.get("email") or "").lower(),
                # El teléfono es opcional en la planilla; el schema lo pide, así que se valida aparte.
                "phone": phone or "000000000", "password": f"{INITIAL_PASSWORD_PREFIX}{dni}",
            }
            try:
                user_data = UserCreate(**data)
            except ValidationError as err:
                skipped.append({"row": n, "reason": _validation_message(err)})
                continue
            if user_data.email in seen or dni in seen:
                skipped.append({"row": n, "reason": "Repetido en la planilla (mismo email o DNI)"})
                continue
            if self.user_repository.get_by_email(user_data.email):
                skipped.append({"row": n, "reason": f"Ya existe un usuario con el email {user_data.email}"})
                continue
            if self.user_repository.get_by_dni(dni):
                skipped.append({"row": n, "reason": f"Ya existe un usuario con el DNI {dni}"})
                continue
            if phone and self.user_repository.get_by_phone(phone):
                skipped.append({"row": n, "reason": f"Ya existe un usuario con el teléfono {phone}"})
                continue
            try:
                expiration = parse_date(row.get("expiration"))
                amount = self._amount(row.get("amount"))
            except ValueError as err:
                skipped.append({"row": n, "reason": str(err)})
                continue

            user = build_user(user_data, RolEnum.CLIENTE, UserStateEnum.HABILITADO_ENTRENAR, current_user.gym_id)
            if not phone:
                user.phone = None
            self.user_repository.create(user)
            seen.update({user_data.email, dni})
            created += 1
            if expiration and amount:
                self.payment_repository.create_payment(Payment(
                    user_id=user.id, amount=amount, payment_method=MetodoPagoEnum.EFECTIVO,
                    expiration_date=dt.datetime.combine(expiration, dt.time(23, 59, 59), tzinfo=dt.timezone.utc),
                ))
                payments += 1
        return {"created": created, "payments": payments, "skipped": skipped, "total_rows": len(rows),
                "initial_password": f"{INITIAL_PASSWORD_PREFIX} + DNI"}

    @staticmethod
    def _amount(value: object) -> Decimal | None:
        if value in (None, ""):
            return None
        text = str(value).replace("$", "").replace(" ", "")
        if "," in text:  # 28.000,50 → 28000.50
            text = text.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+", text):  # 28.000 → 28000 (punto de miles)
            text = text.replace(".", "")
        try:
            amount = Decimal(text)
        except InvalidOperation:
            raise ValueError(f"El monto «{value}» no es un número")
        if amount <= 0:
            raise ValueError("El monto tiene que ser mayor a 0")
        return amount
