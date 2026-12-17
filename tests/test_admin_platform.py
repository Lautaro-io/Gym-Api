"""Admin de plataforma: cobros de suscripción, estadísticas por gimnasio y claves; envío de mails con Resend."""
import datetime as dt
import json


def test_registrar_pago_de_suscripcion_activa_el_gimnasio(client, auth_admin):
    client.patch("/gyms/2", json={"plan_status": "cancelled"}, headers=auth_admin)
    res = client.post("/gyms/2/payments", json={"amount": "20", "payment_method": "transferencia"}, headers=auth_admin)
    assert res.status_code == 201, res.text
    pago = res.json()
    assert pago["currency"] == "USD" and pago["gym_id"] == 2
    hasta = dt.datetime.fromisoformat(pago["paid_until"])
    assert 27 <= (hasta - dt.datetime.now(hasta.tzinfo)).days <= 31
    assert client.get("/gyms/2", headers=auth_admin).json()["plan_status"] == "active"

    # el segundo pago extiende desde el vencimiento anterior
    segundo = client.post("/gyms/2/payments", json={"amount": "20", "payment_method": "transferencia"}, headers=auth_admin).json()
    assert dt.datetime.fromisoformat(segundo["paid_until"]) > hasta + dt.timedelta(days=27)


def test_listado_de_cobros_con_total(client, auth_admin):
    for gym in (1, 2):
        client.post(f"/gyms/{gym}/payments", json={"amount": "20", "payment_method": "efectivo"}, headers=auth_admin)
    res = client.get("/gyms/payments?limit=1", headers=auth_admin)
    assert len(res.json()) == 1 and res.headers["X-Total-Count"] == "2"
    assert len(client.get("/gyms/payments?gym_id=1", headers=auth_admin).json()) == 1
    pid = res.json()[0]["id"]
    assert client.delete(f"/gyms/payments/{pid}", headers=auth_admin).status_code == 204


def test_solo_el_admin_cobra_suscripciones(client):
    assert client.post("/gyms/1/payments", json={"amount": "20", "payment_method": "efectivo"}).status_code == 403
    assert client.get("/gyms/payments").status_code == 403
    assert client.get("/gyms/stats").status_code == 403


def test_estadisticas_por_gimnasio_sin_datos_personales(client, auth_admin):
    stats = {s["gym_id"]: s for s in client.get("/gyms/stats", headers=auth_admin).json()}
    assert stats[1]["members"] == 1 and stats[1]["professors"] == 1 and stats[1]["active_members"] == 1
    assert stats[2]["members"] == 1
    assert set(stats[1]) == {"gym_id", "members", "active_members", "pending_members", "professors", "paid_until"}


def test_admin_cambia_la_clave_de_un_duenio(client, auth_admin):
    res = client.patch("/users/5/password", json={"new_password": "NuevaClave1"}, headers=auth_admin)
    assert res.status_code == 200
    login = client.post("/auth/login", data={"username": "otro.owner@gymsass.com", "password": "NuevaClave1"})
    assert login.status_code == 200
    # a un socio no (no lo ve) y a sí mismo tampoco
    assert client.patch("/users/3/password", json={"new_password": "NuevaClave1"}, headers=auth_admin).status_code == 404
    assert client.patch("/users/4/password", json={"new_password": "NuevaClave1"}, headers=auth_admin).status_code == 400


def test_duenio_cambia_la_clave_de_un_socio(client):
    assert client.patch("/users/3/password", json={"new_password": "ClaveSocio1"}).status_code == 200
    assert client.post("/auth/login", data={"username": "cliente@gymsass.com", "password": "ClaveSocio1"}).status_code == 200
    assert client.patch("/users/3/password", json={"new_password": "corta"}).status_code == 422


def test_profesor_no_cambia_claves(client, auth_profesor):
    assert client.patch("/users/3/password", json={"new_password": "ClaveSocio1"}, headers=auth_profesor).status_code == 403


def test_mail_por_resend(monkeypatch):
    from services import mail_service
    sent = {}

    class _Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(request, timeout=0):
        sent["url"] = request.full_url
        sent["auth"] = request.headers["Authorization"]
        sent["body"] = json.loads(request.data)
        return _Resp()

    monkeypatch.setenv("RESEND_API_KEY", "re_test")
    monkeypatch.setenv("MAIL_FROM", "GymSystem <no-reply@ejemplo.com>")
    monkeypatch.setattr(mail_service.urllib.request, "urlopen", fake_urlopen)
    mail_service.send_mail("socio@ejemplo.com", "Hola", "texto", "<p>html</p>")
    assert sent["url"] == "https://api.resend.com/emails"
    assert sent["auth"] == "Bearer re_test"
    assert sent["body"]["to"] == ["socio@ejemplo.com"] and sent["body"]["from"].endswith("<no-reply@ejemplo.com>")
