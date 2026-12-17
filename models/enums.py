import enum


class RolEnum(str, enum.Enum):
    ADMIN = "admin"            # administrador de la plataforma (sin gimnasio)
    GYM_OWNER = "gym_owner"    # cuenta que administra un gimnasio
    PROFESOR = "profesor"
    CLIENTE = "cliente"


class PlanStatusEnum(str, enum.Enum):
    """Estado de la suscripción de un gimnasio a la plataforma."""
    TRIAL = "trial"            # prueba gratis (vence en gym.trial_ends_at)
    ACTIVE = "active"          # suscripción paga al día
    PAST_DUE = "past_due"      # pago atrasado: sigue entrando, el front avisa
    CANCELLED = "cancelled"    # sin acceso


class UserStateEnum(str, enum.Enum):
    ACTIVO = "activo"
    INACTIVO = "inactivo"
    PENDIENTE_HABILITACION = "pendiente_habilitacion"
    HABILITADO_ENTRENAR = "habilitado_entrenar"

class MetodoPagoEnum(str, enum.Enum):
    TARJETA = "tarjeta"
    EFECTIVO = "efectivo"
    TRANSFERENCIA = "transferencia"
    MERCADO_PAGO = "mercado_pago"


class DiaSemanaEnum(str, enum.Enum):
    LUNES = "lunes"
    MARTES = "martes"
    MIERCOLES = "miercoles"
    JUEVES = "jueves"
    VIERNES = "viernes"
    SABADO = "sabado"
    DOMINGO = "domingo"


class GrupoMuscularEnum(str, enum.Enum):
    PECHO = "pecho"
    ESPALDA = "espalda"
    PIERNA = "pierna"
    HOMBRO = "hombro"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    ABDOMEN = "abdomen"
    GLUTEO = "gluteo"
    FULL_BODY = "full_body"


class MusculoEnum(str, enum.Enum):
    """Músculos específicos (para el mapa muscular). Más fino que GrupoMuscularEnum."""
    ABDOMINALES = "abdominales"
    ABDUCTORES = "abductores"
    ADUCTORES = "aductores"
    ANTEBRAZOS = "antebrazos"
    BICEPS = "biceps"
    CUADRICEPS = "cuadriceps"
    CUELLO = "cuello"
    DORSALES = "dorsales"
    ESPALDA_MEDIA = "espalda_media"
    GEMELOS = "gemelos"
    GLUTEOS = "gluteos"
    HOMBROS = "hombros"
    ISQUIOTIBIALES = "isquiotibiales"
    LUMBARES = "lumbares"
    PECHO = "pecho"
    TRAPECIOS = "trapecios"
    TRICEPS = "triceps"
