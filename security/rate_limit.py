"""Límite de intentos en memoria (ventana deslizante) para las rutas públicas de auth.

Alcanza para una sola instancia (Render free). Con varias instancias habría que pasarlo a Redis.

Se cuenta por IP y, donde hay un email, también por email: así probar claves contra una cuenta
queda frenado aunque el atacante cambie de IP (o falsee X-Forwarded-For).
"""
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request, status

_MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self):
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        """Registra un intento; 429 si `key` ya hizo `limit` intentos en los últimos `window_seconds`."""
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > _MAX_KEYS:
                self._purge(now, window_seconds)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = int(hits[0] + window_seconds - now) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Demasiados intentos. Esperá un momento y probá de nuevo.",
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(now)

    def _purge(self, now: float, window_seconds: int) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - window_seconds]:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # uvicorn corre con --proxy-headers, así que request.client ya es la IP que reporta el proxy de Render.
    return request.client.host if request.client else "desconocida"


def limit_by_ip(scope: str, limit: int, window_seconds: int):
    """Dependencia de FastAPI: `limit` intentos por IP cada `window_seconds` para la ruta `scope`."""
    def dependency(request: Request) -> None:
        limiter.hit(f"{scope}:ip:{client_ip(request)}", limit, window_seconds)
    return dependency


def limit_by_email(scope: str, email: str, limit: int, window_seconds: int) -> None:
    limiter.hit(f"{scope}:email:{email.strip().lower()}", limit, window_seconds)
