"""Endurecimiento de la auditoría: límite de intentos, sesiones atadas a la clave, /health y pool de Neon."""
import html

import pytest
from fastapi import HTTPException

import db as db_module
from security.rate_limit import RateLimiter

NUEVO = {
    "email": "seguro@gymsass.com",
    "password": "Password123",
    "name": "Segura",
    "lastname": "Usuaria",
    "dni": "30300300",
    "phone": "1130300300",
    "gym_slug": "principal",
}


def _login(client, email=NUEVO["email"], password=NUEVO["password"]):
    return client.post("/auth/login", data={"username": email, "password": password})


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# --- Límite de intentos ---

def test_login_frena_despues_de_10_intentos_por_ip(client):
    for _ in range(10):
        assert _login(client, "nadie@gymsass.com", "PasswordMala1").status_code == 401
    res = _login(client, "nadie@gymsass.com", "PasswordMala1")
    assert res.status_code == 429
    assert int(res.headers["Retry-After"]) > 0


def test_login_frena_por_email_aunque_cambie_la_ip():
    limiter = RateLimiter()
    for _ in range(10):
        limiter.hit("login:email:victima@gymsass.com", 10, 900)
    with pytest.raises(HTTPException) as exc:
        limiter.hit("login:email:victima@gymsass.com", 10, 900)
    assert exc.value.status_code == 429
    # Otra cuenta no se ve afectada
    limiter.hit("login:email:otra@gymsass.com", 10, 900)


def test_forgot_password_frena_por_email(client):
    for _ in range(3):
        assert client.post("/auth/forgot-password", json={"email": "owner@gymsass.com"}).status_code == 202
    assert client.post("/auth/forgot-password", json={"email": "owner@gymsass.com"}).status_code == 429


def test_signup_trial_frena_por_ip(client):
    for _ in range(5):
        client.post("/signup/trial", json={})  # 422: igual cuenta como intento
    assert client.post("/signup/trial", json={}).status_code == 429


# --- Cambiar la clave cierra las otras sesiones ---

def test_cambiar_clave_invalida_tokens_viejos_y_devuelve_nuevos(client):
    assert client.post("/auth/register", json=NUEVO).status_code == 201
    viejo = _login(client).json()

    res = client.patch("/auth/password", headers=_bearer(viejo["access_token"]),
                       json={"old_password": NUEVO["password"], "new_password": "PasswordNueva1"})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == NUEVO["email"] and "hashed_password" not in body
    assert body["access_token"] and body["refresh_token"]

    # Los tokens anteriores ya no sirven (ni el access ni el refresh)
    assert client.get("/users/me", headers=_bearer(viejo["access_token"])).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": viejo["refresh_token"]}).status_code == 401

    # Los nuevos sí
    assert client.get("/users/me", headers=_bearer(body["access_token"])).status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]}).status_code == 200


def test_reset_por_el_duenio_cierra_la_sesion_del_socio(client, auth_owner):
    assert client.post("/auth/register", json=NUEVO).status_code == 201
    sesion = _login(client).json()
    socio_id = client.get("/users/me", headers=_bearer(sesion["access_token"])).json()["id"]

    res = client.patch(f"/users/{socio_id}/password", headers=auth_owner, json={"new_password": "ClaveDelDuenio1"})
    assert res.status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": sesion["refresh_token"]}).status_code == 401


def test_refresh_conserva_recordarme(client):
    import jwt as pyjwt
    from security.jwt_service import ALGORITHM, SECRET_KEY

    assert client.post("/auth/register", json=NUEVO).status_code == 201
    login = client.post("/auth/login", data={"username": NUEVO["email"], "password": NUEVO["password"],
                                             "remember": "true"}).json()
    nuevo = client.post("/auth/refresh", json={"refresh_token": login["refresh_token"]}).json()
    assert pyjwt.decode(nuevo["refresh_token"], SECRET_KEY, algorithms=[ALGORITHM])["rem"] is True


# --- Varios ---

def test_health(client):
    res = client.get("/health", headers={})
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_pool_de_neon():
    opts = db_module._engine_options(
        "postgresql+psycopg://u:p@ep-algo-pooler.sa-east-1.aws.neon.tech/neondb")
    assert opts["connect_args"] == {"sslmode": "require", "prepare_threshold": None}
    assert opts["pool_pre_ping"] is True

    con_ssl = db_module._engine_options("postgresql+psycopg://u:p@ep-algo.neon.tech/neondb?sslmode=require")
    assert con_ssl["connect_args"] == {}
    assert db_module._engine_options("sqlite://") == {}


def test_mail_de_reset_escapa_el_nombre(client, monkeypatch):
    enviados = []
    monkeypatch.setattr("controllers.auth_controller.send_mail", lambda *args: enviados.append(args))
    registro = {**NUEVO, "name": "<b>Malo</b>"}
    assert client.post("/auth/register", json=registro).status_code == 201

    assert client.post("/auth/forgot-password", json={"email": NUEVO["email"]}).status_code == 202
    cuerpo_html = enviados[0][3]
    assert "<b>Malo</b>" not in cuerpo_html
    assert html.escape("<b>Malo</b>") in cuerpo_html
