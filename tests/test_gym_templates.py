"""Plantillas propias de cada gimnasio: alta, permisos, guardar desde una rutina y aplicarla a un socio.

Datos (conftest): gimnasio 1 = owner(1), profesor(2), cliente(3, con perfil); gimnasio 2 = owner(5).
Catálogo: ejercicio 1 "Press de banca".
"""
HOY = "2026-12-17"
PLANTILLA = {
    "name": "Pecho del lunes",
    "level": "Intermedio",
    "exercises": [
        {"exercise_id": 1, "day": "lunes", "sets": 4, "repetitions": "10", "rest": 90},
        {"exercise_id": 1, "day": "jueves", "sets": 3, "repetitions": "12", "rest": 60},
    ],
}


def _crear(client, headers=None, body=PLANTILLA):
    res = client.post("/routines/templates", json=body, headers=headers or {})
    assert res.status_code == 201, res.text
    return res.json()


def test_crear_y_listar_primero_las_del_gimnasio(client):
    creada = _crear(client)
    assert creada["id"] == f"gym-{creada['template_id']}" and creada["source"] == "gym"
    assert [d["day"] for d in creada["days"]] == ["lunes", "jueves"]
    assert creada["editable"] is True and creada["author"]
    lista = client.get("/routines/templates").json()
    assert lista[0]["id"] == creada["id"]
    assert {t["source"] for t in lista} == {"gym", "builtin"}


def test_otro_gimnasio_no_la_ve(client, auth_other_owner):
    creada = _crear(client)
    ids = {t["id"] for t in client.get("/routines/templates", headers=auth_other_owner).json()}
    assert creada["id"] not in ids
    assert client.get(f"/routines/templates/{creada['template_id']}", headers=auth_other_owner).status_code == 404


def test_profesor_edita_las_suyas_y_no_las_del_duenio(client, auth_profesor):
    del_duenio = _crear(client)
    res = client.patch(f"/routines/templates/{del_duenio['template_id']}", json={"name": "Otro nombre"},
                       headers=auth_profesor)
    assert res.status_code == 403
    vista = client.get(f"/routines/templates/{del_duenio['template_id']}", headers=auth_profesor).json()
    assert vista["editable"] is False

    propia = _crear(client, auth_profesor)
    res = client.patch(f"/routines/templates/{propia['template_id']}", headers=auth_profesor, json={
        "name": "Pecho corto", "exercises": [{"exercise_id": 1, "day": "martes", "sets": 3, "repetitions": "8", "rest": 120}],
    })
    assert res.status_code == 200
    assert res.json()["name"] == "Pecho corto" and [d["day"] for d in res.json()["days"]] == ["martes"]


def test_el_duenio_edita_y_borra_las_del_profesor(client, auth_profesor):
    propia = _crear(client, auth_profesor)
    assert client.patch(f"/routines/templates/{propia['template_id']}", json={"level": "Avanzado"}).status_code == 200
    assert client.delete(f"/routines/templates/{propia['template_id']}").status_code == 204
    assert client.get(f"/routines/templates/{propia['template_id']}").status_code == 404


def test_ejercicio_inexistente_da_422(client):
    body = {**PLANTILLA, "exercises": [{"exercise_id": 999, "day": "lunes", "sets": 3, "repetitions": "10", "rest": 60}]}
    assert client.post("/routines/templates", json=body).status_code == 422


def test_cliente_y_admin_no_usan_plantillas(client, auth_cliente, auth_admin):
    assert client.post("/routines/templates", json=PLANTILLA, headers=auth_cliente).status_code == 403
    assert client.get("/routines/templates", headers=auth_admin).status_code == 403


def test_guardar_rutina_como_plantilla_y_aplicarla(client):
    rutina = client.post("/routines", json={"user_id": 3, "date_generated": HOY}).json()
    client.post(f"/routines/{rutina['id']}/exercises",
                json={"exercise_id": 1, "day": "miercoles", "sets": 5, "repetitions": "5", "position": 1, "rest": 180})
    res = client.post("/routines/templates/from-routine", json={"routine_id": rutina["id"], "name": "Fuerza básica"})
    assert res.status_code == 201, res.text
    plantilla = res.json()
    assert plantilla["days"][0]["day"] == "miercoles" and plantilla["days"][0]["exercises"][0]["sets"] == 5

    nueva = client.post("/routines/from-template",
                        json={"user_id": 3, "template_id": plantilla["id"], "date_generated": HOY})
    assert nueva.status_code == 201, nueva.text
    ej = nueva.json()["exercises"]
    assert len(ej) == 1 and ej[0]["day"] == "miercoles" and ej[0]["repetitions"] == "5"


def test_rutina_vacia_no_se_guarda_como_plantilla(client):
    rutina = client.post("/routines", json={"user_id": 3, "date_generated": HOY}).json()
    res = client.post("/routines/templates/from-routine", json={"routine_id": rutina["id"], "name": "Vacía"})
    assert res.status_code == 422


def test_plantilla_de_otro_gimnasio_no_se_aplica(client, auth_other_owner):
    ajena = _crear(client, auth_other_owner)
    res = client.post("/routines/from-template", json={"user_id": 3, "template_id": ajena["id"], "date_generated": HOY})
    assert res.status_code == 404
