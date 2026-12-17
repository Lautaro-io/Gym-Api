"""Aislamiento entre gimnasios y alcance del admin de plataforma.

Datos (conftest): gimnasio 1 = owner(1), profesor(2), cliente(3).
                  gimnasio 2 = owner(5), cliente(6, con perfil 4).
                  admin de plataforma = 4 (sin gimnasio).
"""
from datetime import date, datetime, timedelta, timezone

FUTURO = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()


# --- Usuarios ---

def test_owner_solo_ve_su_gimnasio(client):
    ids = {u["id"] for u in client.get("/users").json()}
    assert ids == {1, 2, 3}


def test_otro_owner_solo_ve_el_suyo(client, auth_other_owner):
    ids = {u["id"] for u in client.get("/users", headers=auth_other_owner).json()}
    assert ids == {5, 6}


def test_admin_solo_ve_cuentas_de_gimnasios(client, auth_admin):
    # dueños (1 y 5) y el admin (4); nunca socios ni profesores
    assert {u["id"] for u in client.get("/users", headers=auth_admin).json()} == {1, 4, 5}
    assert {u["id"] for u in client.get("/users?gym_id=2", headers=auth_admin).json()} == {5}
    assert client.get("/users?rol=cliente", headers=auth_admin).json() == []
    assert client.get("/users/3", headers=auth_admin).status_code == 404


def test_owner_ignora_gym_id_ajeno(client):
    # Un gym_owner no puede ver otro gimnasio pasando ?gym_id=
    ids = {u["id"] for u in client.get("/users?gym_id=2").json()}
    assert ids == {1, 2, 3}


def test_usuario_de_otro_gym_es_404(client):
    assert client.get("/users/6").status_code == 404
    assert client.patch("/users/6", json={"name": "Hackeado"}).status_code == 404
    assert client.patch("/users/6/habilitar").status_code == 404
    assert client.delete("/users/6").status_code == 404


def test_owner_crea_usuario_en_su_gym(client):
    payload = {
        "email": "profe2@gymsass.com", "password": "Password123", "name": "Profe",
        "lastname": "Nuevo", "dni": "88888888", "phone": "1100000088", "rol": "profesor",
    }
    response = client.post("/users", json=payload)
    assert response.status_code == 201
    assert response.json()["gym_id"] == 1
    assert response.json()["rol"] == "profesor"


def test_owner_no_crea_admins(client):
    payload = {
        "email": "x@gymsass.com", "password": "Password123", "name": "Xxx",
        "lastname": "Yyy", "dni": "88888889", "phone": "1100000089", "rol": "admin",
    }
    assert client.post("/users", json=payload).status_code == 422


def test_owner_no_asigna_gym_owner_ni_admin(client):
    assert client.patch("/users/3/rol", json={"rol": "gym_owner"}).status_code == 403
    assert client.patch("/users/3/rol", json={"rol": "admin"}).status_code == 403
    assert client.patch("/users/3/rol", json={"rol": "profesor"}).status_code == 200


def test_admin_no_opera_socios_pero_si_gym_owners(client, auth_admin):
    assert client.patch("/users/3", json={"name": "Nombre"}, headers=auth_admin).status_code == 404
    assert client.patch("/users/5", json={"name": "Dueño Editado"}, headers=auth_admin).status_code == 200
    assert client.delete("/users/5", headers=auth_admin).status_code == 204


def test_usuario_dado_de_baja_no_entra(client, auth_cliente):
    assert client.delete("/users/3").status_code == 204
    response = client.get("/users/me", headers=auth_cliente)
    assert response.status_code == 403
    assert response.json()["detail"] == "Usuario dado de baja"


# --- Pagos ---

def test_no_se_cobra_a_otro_gym(client):
    payload = {"user_id": 6, "amount": "1000", "payment_method": "efectivo", "expiration_date": FUTURO}
    assert client.post("/payment", json=payload).status_code == 404


def test_pagos_filtrados(client, auth_other_owner):
    client.post("/payment", json={"user_id": 3, "amount": "1000", "payment_method": "efectivo",
                                  "expiration_date": FUTURO})
    other = client.post("/payment", json={"user_id": 6, "amount": "500", "payment_method": "efectivo",
                                          "expiration_date": FUTURO}, headers=auth_other_owner)
    assert other.status_code == 201
    assert [p["user_id"] for p in client.get("/payment").json()] == [3]
    assert client.get(f"/payment/{other.json()['id']}").status_code == 404
    assert client.delete(f"/payment/{other.json()['id']}").status_code == 404
    assert client.get("/payment/6/status").status_code == 404


def test_admin_no_ve_cobros_ni_datos_de_socios(client, auth_admin):
    client.post("/payment", json={"user_id": 3, "amount": "1000", "payment_method": "efectivo",
                                  "expiration_date": FUTURO})
    assert client.get("/payment", headers=auth_admin).status_code == 403
    assert client.get("/payment/3/status", headers=auth_admin).status_code == 403
    assert client.get("/routines", headers=auth_admin).status_code == 403
    assert client.get("/sport-profiles", headers=auth_admin).status_code == 403
    payload = {"user_id": 3, "amount": "1000", "payment_method": "efectivo", "expiration_date": FUTURO}
    assert client.post("/payment", json=payload, headers=auth_admin).status_code == 403


# --- Perfiles y rutinas ---

def test_perfiles_filtrados(client):
    ids = {p["id"] for p in client.get("/sport-profiles").json()}
    assert 4 not in ids
    assert client.get("/sport-profiles/4").status_code == 404


def test_rutinas_de_otro_gym(client, auth_profesor, auth_other_owner):
    hoy = date.today().isoformat()
    # El profesor del gym 1 no puede crear rutina a un socio del gym 2
    response = client.post("/routines", json={"user_id": 6, "date_generated": hoy}, headers=auth_profesor)
    assert response.status_code == 404

    # Rutina creada en el gym 2 es invisible para el gym 1
    rutina = client.post("/routines", json={"user_id": 6, "date_generated": hoy}, headers=auth_other_owner)
    assert rutina.status_code == 201
    rid = rutina.json()["id"]
    assert client.get(f"/routines/{rid}", headers=auth_profesor).status_code == 404
    assert client.patch(f"/routines/{rid}", json={"state": False}, headers=auth_profesor).status_code == 404
    assert client.get(f"/routines/{rid}/exercises", headers=auth_profesor).status_code == 404
    payload = {"exercise_id": 1, "day": "lunes", "sets": 3, "repetitions": "10", "position": 1, "rest": 60}
    assert client.post(f"/routines/{rid}/exercises", json=payload, headers=auth_profesor).status_code == 404
    assert rid not in {r["id"] for r in client.get("/routines", headers=auth_profesor).json()}


# --- Registro ---

def test_registro_en_gym(client):
    payload = {
        "email": "socio@gymsass.com", "password": "Password123", "name": "Socio",
        "lastname": "Nuevo", "dni": "99999999", "phone": "1100000099", "gym_slug": "otro",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["gym_id"] == 2
    assert response.json()["rol"] == "cliente"


def test_registro_gym_inexistente(client):
    payload = {
        "email": "socio@gymsass.com", "password": "Password123", "name": "Socio",
        "lastname": "Nuevo", "dni": "99999999", "phone": "1100000099", "gym_slug": "no-existe",
    }
    assert client.post("/auth/register", json=payload).status_code == 404
