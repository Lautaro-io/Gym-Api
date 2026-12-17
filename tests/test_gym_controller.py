"""CRUD de gimnasios (admin de plataforma) y /gyms/me (gym_owner)."""

GYM_NUEVO = {"name": "Gym Norte", "slug": "gym-norte", "address": "Calle 123", "phone": "1144445555"}

OWNER_NUEVO = {
    "email": "norte@gymsass.com",
    "password": "Password123",
    "name": "Dueño",
    "lastname": "Norte",
    "dni": "77777777",
    "phone": "1100000077",
}


def test_admin_crea_gimnasio(client, auth_admin):
    response = client.post("/gyms", json=GYM_NUEVO, headers=auth_admin)
    assert response.status_code == 201
    assert response.json()["slug"] == "gym-norte"
    assert response.json()["active"] is True


def test_slug_duplicado(client, auth_admin):
    response = client.post("/gyms", json=dict(GYM_NUEVO, slug="principal"), headers=auth_admin)
    assert response.status_code == 409


def test_slug_invalido(client, auth_admin):
    response = client.post("/gyms", json=dict(GYM_NUEVO, slug="Gym Norte!"), headers=auth_admin)
    assert response.status_code == 422


def test_gym_owner_no_crea_gimnasios(client):
    response = client.post("/gyms", json=GYM_NUEVO)
    assert response.status_code == 403


def test_admin_lista_gimnasios(client, auth_admin):
    response = client.get("/gyms", headers=auth_admin)
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_gym_owner_no_lista_gimnasios(client):
    assert client.get("/gyms").status_code == 403


def test_admin_crea_gym_owner(client, auth_admin):
    gym_id = client.post("/gyms", json=GYM_NUEVO, headers=auth_admin).json()["id"]
    response = client.post(f"/gyms/{gym_id}/owner", json=OWNER_NUEVO, headers=auth_admin)
    assert response.status_code == 201
    assert response.json()["rol"] == "gym_owner"
    assert response.json()["gym_id"] == gym_id


def test_crea_gym_owner_gimnasio_inexistente(client, auth_admin):
    response = client.post("/gyms/999/owner", json=OWNER_NUEVO, headers=auth_admin)
    assert response.status_code == 404


def test_gym_me(client):
    response = client.get("/gyms/me")
    assert response.status_code == 200
    assert response.json()["slug"] == "principal"


def test_gym_me_update_no_cambia_slug(client):
    response = client.patch("/gyms/me", json={"name": "Principal Renovado", "slug": "hack"})
    assert response.status_code == 200
    assert response.json()["name"] == "Principal Renovado"
    assert response.json()["slug"] == "principal"


def test_gym_public(client):
    response = client.get("/gyms/public/principal", headers={})
    assert response.status_code == 200
    assert response.json() == {"name": "Gimnasio principal", "slug": "principal"}


def test_gym_suspendido_bloquea_a_sus_usuarios(client, auth_admin, auth_cliente):
    assert client.delete("/gyms/1", headers=auth_admin).status_code == 204

    # Token vigente, pero el gimnasio está suspendido
    response = client.get("/users/me", headers=auth_cliente)
    assert response.status_code == 403
    assert response.json()["detail"] == "El gimnasio está suspendido"

    # El registro público también se cierra
    assert client.get("/gyms/public/principal").status_code == 404

    # Reactivar
    assert client.patch("/gyms/1", json={"active": True}, headers=auth_admin).status_code == 200
    assert client.get("/users/me", headers=auth_cliente).status_code == 200
