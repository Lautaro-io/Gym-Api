"""Prueba gratis de 30 días: alta pública, estado y bloqueo al vencer."""
from datetime import datetime, timedelta, timezone

import db as db_module
from models import Gym
from models.enums import PlanStatusEnum

SIGNUP = {
    "gym": {"name": "Gym Sur", "slug": "gym-sur", "address": "Calle Sur 1", "phone": "1140000099"},
    "owner": {
        "email": "duenio@sur.com",
        "password": "Password123",
        "name": "Laura",
        "lastname": "Sur",
        "dni": "30111222",
        "phone": "1130111222",
    },
}


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _set_gym(gym_id: int, **values) -> None:
    session = db_module.SessionLocal()
    try:
        gym = session.get(Gym, gym_id)
        for campo, valor in values.items():
            setattr(gym, campo, valor)
        session.commit()
    finally:
        session.close()


def test_signup_trial_crea_gym_y_entra_logueado(client):
    response = client.post("/signup/trial", json=SIGNUP, headers={})
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"] and body["refresh_token"]
    assert body["gym"]["plan_status"] == "trial"
    assert body["gym"]["trial_days_left"] == 30
    assert body["gym"]["has_access"] is True

    me = client.get("/users/me", headers=_bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["rol"] == "gym_owner"
    assert me.json()["gym_id"] == body["gym"]["id"]

    # Ya puede operar su gimnasio
    assert client.get("/users", headers=_bearer(body["access_token"])).status_code == 200


def test_signup_slug_repetido(client):
    payload = {**SIGNUP, "gym": {**SIGNUP["gym"], "slug": "principal"}}
    response = client.post("/signup/trial", json=payload)
    assert response.status_code == 409


def test_signup_email_repetido_no_deja_gym_huerfano(client):
    payload = {**SIGNUP, "owner": {**SIGNUP["owner"], "email": "owner@gymsass.com"}}
    assert client.post("/signup/trial", json=payload).status_code == 409
    # El slug sigue libre: no se creó el gimnasio a medias
    assert client.get("/gyms/slug-available?slug=gym-sur").json()["available"] is True


def test_slug_available(client):
    assert client.get("/gyms/slug-available?slug=principal").json() == {"slug": "principal", "available": False}
    assert client.get("/gyms/slug-available?slug=libre").json()["available"] is True


def test_gyms_me_muestra_la_suscripcion(client):
    body = client.get("/gyms/me").json()
    assert body["plan_status"] == "active"
    assert body["trial_days_left"] is None
    assert body["has_access"] is True


def test_prueba_vencida_bloquea_con_402(client, auth_cliente, auth_profesor):
    _set_gym(1, plan_status=PlanStatusEnum.TRIAL,
             trial_ends_at=datetime.now(timezone.utc) - timedelta(minutes=1))

    # Socios y profesores no pueden usar nada
    response = client.get("/routines/me", headers=auth_cliente)
    assert response.status_code == 402
    assert "prueba gratis terminó" in response.json()["detail"]
    assert client.get("/users", headers=auth_profesor).status_code == 402

    # El dueño solo ve su estado (para el paywall), no opera
    assert client.get("/users/me").status_code == 200
    gym = client.get("/gyms/me").json()
    assert gym["has_access"] is False
    assert gym["trial_days_left"] == 0
    assert client.get("/users").status_code == 402


def test_login_con_prueba_vencida(client):
    signup = client.post("/signup/trial", json=SIGNUP).json()
    _set_gym(signup["gym"]["id"], trial_ends_at=datetime.now(timezone.utc) - timedelta(days=1))

    # El dueño puede loguearse igual (para pagar)
    login = client.post("/auth/login", data={"username": SIGNUP["owner"]["email"],
                                             "password": SIGNUP["owner"]["password"]})
    assert login.status_code == 200
    # Refresh también
    refresh = client.post("/auth/refresh", json={"refresh_token": signup["refresh_token"]})
    assert refresh.status_code == 200


def test_admin_activa_la_suscripcion(client, auth_admin, auth_cliente):
    _set_gym(1, plan_status=PlanStatusEnum.TRIAL,
             trial_ends_at=datetime.now(timezone.utc) - timedelta(days=1))
    assert client.get("/users/me", headers=auth_cliente).status_code == 402

    response = client.patch("/gyms/1", json={"plan_status": "active"}, headers=auth_admin)
    assert response.status_code == 200
    assert response.json()["has_access"] is True
    assert client.get("/routines/me", headers=auth_cliente).status_code == 200


def test_cancelado_bloquea(client, auth_admin, auth_cliente):
    client.patch("/gyms/1", json={"plan_status": "cancelled"}, headers=auth_admin)
    response = client.get("/routines/me", headers=auth_cliente)
    assert response.status_code == 402
    assert response.json()["detail"] == "La suscripción del gimnasio no está activa."


def test_past_due_sigue_entrando(client, auth_admin, auth_cliente):
    client.patch("/gyms/1", json={"plan_status": "past_due"}, headers=auth_admin)
    assert client.get("/routines/me", headers=auth_cliente).status_code == 200


def test_trial_sin_fecha_es_400(client, auth_admin):
    response = client.patch("/gyms/1", json={"plan_status": "trial"}, headers=auth_admin)
    assert response.status_code == 400
