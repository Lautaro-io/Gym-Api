import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from models.enums import GrupoMuscularEnum, MusculoEnum

# watch?v=ID, youtu.be/ID, /shorts/ID, /embed/ID (ID de 11 caracteres)
_YOUTUBE_ID = re.compile(
    r"^(?:https?://)?(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})(?:[?&#].*)?$"
)


def normalize_youtube_url(value: Optional[str]) -> Optional[str]:
    """Acepta cualquier link de YouTube y lo guarda en formato canónico. Vacío → None."""
    if value is None or not value.strip():
        return None
    match = _YOUTUBE_ID.match(value.strip())
    if not match:
        raise ValueError("El video tiene que ser un link de YouTube")
    return f"https://www.youtube.com/watch?v={match.group(1)}"


def normalize_image_url(value: Optional[str]) -> Optional[str]:
    """URL externa http(s) o ruta de una imagen subida (/media/...). Vacío → None."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not (value.startswith(("http://", "https://")) or value.startswith("/media/")):
        raise ValueError("La imagen tiene que ser una URL http(s)")
    return value


def split_muscles(value):
    """La BD guarda "pecho,triceps"; la API expone ["pecho", "triceps"]."""
    if value is None:
        return []
    if isinstance(value, str):
        return [m for m in value.split(",") if m]
    return value


def join_muscles(muscles: Optional[list[MusculoEnum]]) -> Optional[str]:
    if not muscles:
        return None
    # Sin repetidos y en orden estable.
    return ",".join(dict.fromkeys(MusculoEnum(m).value for m in muscles))


class _MediaFields(BaseModel):
    image_url: Optional[str] = Field(None, max_length=500)
    video_url: Optional[str] = Field(None, max_length=500)

    @field_validator("video_url")
    @classmethod
    def _video(cls, value: Optional[str]) -> Optional[str]:
        return normalize_youtube_url(value)

    @field_validator("image_url")
    @classmethod
    def _image(cls, value: Optional[str]) -> Optional[str]:
        return normalize_image_url(value)


class ExerciseCreate(_MediaFields):
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    muscular_group: GrupoMuscularEnum
    primary_muscles: list[MusculoEnum] = Field(..., min_length=1, max_length=6)
    secondary_muscles: list[MusculoEnum] = Field(default_factory=list, max_length=8)

    @field_validator("name")
    @classmethod
    def _name_trim(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("El nombre necesita al menos 3 letras")
        return v


class ExerciseUpdate(_MediaFields):
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    muscular_group: Optional[GrupoMuscularEnum] = None
    primary_muscles: Optional[list[MusculoEnum]] = Field(None, max_length=6)
    secondary_muscles: Optional[list[MusculoEnum]] = Field(None, max_length=8)


class ExerciseResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    muscular_group: GrupoMuscularEnum
    image_url: Optional[str] = None
    video_url: Optional[str] = None
    primary_muscles: list[MusculoEnum] = []
    secondary_muscles: list[MusculoEnum] = []

    model_config = ConfigDict(from_attributes=True)

    @field_validator("primary_muscles", "secondary_muscles", mode="before")
    @classmethod
    def _split(cls, value):
        return split_muscles(value)
