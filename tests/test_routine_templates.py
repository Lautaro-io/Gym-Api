"""Plantillas de rutina: listado y creación de la rutina de un socio desde una plantilla."""
from services.routine_templates import TEMPLATES

HOY = "2026-12-17"


def _crear_ejercicio(client, auth_admin, nombre, musculo="pecho", grupo="pecho"):
    res = client.post("/exercises", json={"name": nombre, "muscular_group": grupo, "primary_muscles": [musculo]},
                      headers=auth_admin)
    assert res.status_code == 201, res.text


def test_lista_las_plantillas(client):
    res = client.get("/routines/templates")
    assert res.status_code == 200
    ids = {t["id"] for t in res.json()}
    assert ids == {t["id"] for t in TEMPLATES}
    full = next(t for t in res.json() if t["id"] == "full-body-3")
    assert full["days_per_week"] == 3
    assert [d["day"] for d in full["days"]] == ["lunes", "miercoles", "viernes"]


def test_cliente_no_ve_plantillas(client, auth_cliente):
    assert client.get("/routines/templates", headers=auth_cliente).status_code == 403


def test_crea_la_rutina_con_los_ejercicios_del_catalogo(client, auth_admin):
    # el catálogo de tests no tiene los nombres de la plantilla: se crean dos y el resto se saltea
    _crear_ejercicio(client, auth_admin, "Sentadilla con barra", "cuadriceps", "pierna")
    _crear_ejercicio(client, auth_admin, "Plancha", "abdominales", "abdomen")
    res = client.post("/routines/from-template", json={"user_id": 3, "template_id": "full-body-3", "date_generated": HOY})
    assert res.status_code == 201, res.text
    rutina = res.json()
    assert rutina["user_id"] == 3
    nombres = sorted(e["exercise"]["name"] for e in rutina["exercises"])
    assert nombres == ["Plancha", "Sentadilla con barra"]
    lunes = [e for e in rutina["exercises"] if e["day"] == "lunes"]
    assert [e["position"] for e in lunes] == [1, 2]


def test_plantilla_inexistente_da_404(client):
    res = client.post("/routines/from-template", json={"user_id": 3, "template_id": "no-existe", "date_generated": HOY})
    assert res.status_code == 404


def test_socio_de_otro_gimnasio_da_404(client):
    res = client.post("/routines/from-template", json={"user_id": 6, "template_id": "full-body-3", "date_generated": HOY})
    assert res.status_code == 404
