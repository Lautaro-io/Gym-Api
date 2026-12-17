"""Filtros y paginación de /users y /payment, validación de ejercicios y 'olvidé mi contraseña'."""
from datetime import date, datetime, timedelta, timezone

from repositories.gym_repository import GymRepository
from repositories.user_repository import UserRepository
from services.auth_service import AuthService
import db as db_module

FUTURO = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()


# --- Usuarios ---

def test_users_filtra_por_rol_y_estado(client):
    clientes = client.get("/users?rol=cliente").json()
    assert {u["id"] for u in clientes} == {3}
    activos = client.get("/users?state=activo").json()
    assert {u["id"] for u in activos} == {1, 2}


def test_users_busca_por_texto(client):
    res = client.get("/users?q=profe")
    assert [u["email"] for u in res.json()] == ["profe@gymsass.com"]


def test_users_pagina_con_total(client, auth_admin):
    res = client.get("/users?limit=2&offset=0", headers=auth_admin)
    assert res.status_code == 200
    assert len(res.json()) == 2
    assert res.headers["X-Total-Count"] == "3"  # el admin solo ve dueños y admins
    segunda = client.get("/users?limit=2&offset=2", headers=auth_admin).json()
    assert {u["id"] for u in segunda}.isdisjoint({u["id"] for u in res.json()})


def test_users_filtro_no_sale_del_gimnasio(client):
    # el owner del gimnasio 1 nunca ve clientes del gimnasio 2, aunque filtre por rol
    assert 6 not in {u["id"] for u in client.get("/users?rol=cliente").json()}


# --- Pagos ---

def _pagar(client, user_id=3):
    res = client.post("/payment", json={"user_id": user_id, "amount": "28000", "payment_method": "efectivo",
                                         "expiration_date": FUTURO})
    assert res.status_code == 201


def test_payments_filtra_por_fecha(client):
    _pagar(client)
    hoy = date.today()
    # SQLite guarda la hora en UTC: a la noche en Argentina ya es "mañana", por eso el rango llega a mañana
    del_mes = client.get(f"/payment?desde={hoy - timedelta(days=1)}&hasta={hoy + timedelta(days=1)}")
    assert len(del_mes.json()) == 1
    assert del_mes.headers["X-Total-Count"] == "1"
    viejos = client.get(f"/payment?hasta={hoy - timedelta(days=40)}")
    assert viejos.json() == []


def test_payments_paginan(client):
    _pagar(client)
    _pagar(client)
    res = client.get("/payment?limit=1")
    assert len(res.json()) == 1
    assert res.headers["X-Total-Count"] == "2"


# --- Ejercicios ---

def test_ejercicio_con_una_letra_da_422(client, auth_admin):
    res = client.post("/exercises", json={"name": "a", "muscular_group": "pecho", "primary_muscles": ["pecho"]},
                      headers=auth_admin)
    assert res.status_code == 422


def test_ejercicio_sin_musculo_principal_da_422(client, auth_admin):
    res = client.post("/exercises", json={"name": "Remo bajo", "muscular_group": "espalda"}, headers=auth_admin)
    assert res.status_code == 422


# --- Olvidé mi contraseña ---

def _link(email: str):
    db = db_module.SessionLocal()  # conftest la apunta a la base de tests
    try:
        return AuthService(UserRepository(db), GymRepository(db)).password_reset_link(email)
    finally:
        db.close()


def test_forgot_responde_igual_exista_o_no(client):
    a = client.post("/auth/forgot-password", json={"email": "cliente@gymsass.com"})
    b = client.post("/auth/forgot-password", json={"email": "nadie@gymsass.com"})
    assert a.status_code == b.status_code == 202
    assert a.json() == b.json()


def test_reset_cambia_la_clave_y_el_link_sirve_una_vez(client):
    _, link = _link("cliente@gymsass.com")
    token = link.split("token=")[1]
    res = client.post("/auth/reset-password", json={"token": token, "new_password": "NuevaClave1"})
    assert res.status_code == 200
    login = client.post("/auth/login", data={"username": "cliente@gymsass.com", "password": "NuevaClave1"})
    assert login.status_code == 200
    again = client.post("/auth/reset-password", json={"token": token, "new_password": "OtraClave22"})
    assert again.status_code == 400


def test_reset_con_token_invalido_da_400(client):
    res = client.post("/auth/reset-password", json={"token": "no-es-un-token", "new_password": "NuevaClave1"})
    assert res.status_code == 400


def test_access_token_no_sirve_como_reset(client):
    from security.jwt_service import create_access_token
    res = client.post("/auth/reset-password", json={"token": create_access_token({"sub": "3"}),
                                                     "new_password": "NuevaClave1"})
    assert res.status_code == 400


# --- Recordarme ---

def _exp_days(token: str) -> float:
    import jwt as pyjwt
    from security.jwt_service import ALGORITHM, SECRET_KEY
    payload = pyjwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    return (payload["exp"] - payload["iat"]) / 86400


def test_refresh_con_recordarme_dura_30_dias_y_se_mantiene(client):
    from security.jwt_service import create_refresh_token
    token = create_refresh_token({"sub": "3"}, remember=True)
    assert round(_exp_days(token)) == 30
    res = client.post("/auth/refresh", json={"refresh_token": token})
    assert res.status_code == 200
    assert round(_exp_days(res.json()["refresh_token"])) == 30


def test_refresh_sin_recordarme_dura_lo_normal(client):
    from security.jwt_service import REFRESH_TOKEN_EXPIRE_DAYS, create_refresh_token
    token = create_refresh_token({"sub": "3"})
    res = client.post("/auth/refresh", json={"refresh_token": token})
    assert round(_exp_days(res.json()["refresh_token"])) == REFRESH_TOKEN_EXPIRE_DAYS


def test_login_con_recordarme(client):
    _, link = _link("cliente@gymsass.com")
    client.post("/auth/reset-password", json={"token": link.split("token=")[1], "new_password": "NuevaClave1"})
    res = client.post("/auth/login", data={"username": "cliente@gymsass.com", "password": "NuevaClave1", "remember": "true"})
    assert res.status_code == 200
    assert round(_exp_days(res.json()["refresh_token"])) == 30
