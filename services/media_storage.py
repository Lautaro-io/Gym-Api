"""Guardado local de imágenes subidas (se sirven en /media por StaticFiles, ver main.py).

Para producción convendría un bucket (S3, Cloudinary...): el resto del código solo
conoce la URL pública que devuelve `save_image`, así que el cambio queda acá.
"""
import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", "media"))
MEDIA_URL_PREFIX = "/media/"
MAX_IMAGE_BYTES = 2 * 1024 * 1024

# Se valida por el contenido real (magic bytes), no por la extensión ni el Content-Type.
_SIGNATURES = {
    "jpg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "gif": lambda b: b[:6] in (b"GIF87a", b"GIF89a"),
}


def _detect_extension(data: bytes) -> str | None:
    return next((ext for ext, check in _SIGNATURES.items() if check(data)), None)


async def save_image(upload: UploadFile, folder: str, prefix: str) -> str:
    """Valida y guarda la imagen subida; devuelve su URL pública (/media/<folder>/<archivo>)."""
    return save_image_bytes(await upload.read(MAX_IMAGE_BYTES + 1), folder, prefix)


def save_image_bytes(data: bytes, folder: str, prefix: str) -> str:
    """Igual que save_image pero con los bytes ya leídos (lo usan los scripts de carga)."""
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail="La imagen no puede pesar más de 2 MB")
    ext = _detect_extension(data)
    if ext is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="Formato no soportado: usá JPG, PNG, WEBP o GIF")
    target_dir = MEDIA_ROOT / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}-{uuid.uuid4().hex[:10]}.{ext}"
    (target_dir / filename).write_bytes(data)
    return f"{MEDIA_URL_PREFIX}{folder}/{filename}"


def delete_local_file(url: str | None) -> None:
    """Borra el archivo si la URL apunta a /media (las URLs externas no se tocan)."""
    if not url or not url.startswith(MEDIA_URL_PREFIX):
        return
    relative = url[len(MEDIA_URL_PREFIX):]
    path = (MEDIA_ROOT / relative).resolve()
    # Evita borrar algo fuera de MEDIA_ROOT con rutas tipo ../
    if MEDIA_ROOT.resolve() in path.parents and path.is_file():
        path.unlink()
