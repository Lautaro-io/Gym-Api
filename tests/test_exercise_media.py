"""Imagen (subida por el admin) y video de YouTube de los ejercicios."""
import pytest

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.mark.parametrize("link", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ?t=10",
    "youtube.com/shorts/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ",
])
def test_video_youtube_se_normaliza(client, auth_admin, link):
    response = client.patch("/exercises/1", json={"video_url": link}, headers=auth_admin)
    assert response.status_code == 200
    assert response.json()["video_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_video_que_no_es_youtube_es_422(client, auth_admin):
    response = client.patch("/exercises/1", json={"video_url": "https://vimeo.com/123"}, headers=auth_admin)
    assert response.status_code == 422


def test_video_vacio_lo_borra(client, auth_admin):
    client.patch("/exercises/1", json={"video_url": "https://youtu.be/dQw4w9WgXcQ"}, headers=auth_admin)
    response = client.patch("/exercises/1", json={"video_url": ""}, headers=auth_admin)
    assert response.json()["video_url"] is None


def test_crear_con_imagen_externa(client):
    payload = {"name": "Remo", "muscular_group": "espalda", "primary_muscles": ["dorsales"], "image_url": "https://cdn.ejemplo.com/remo.jpg"}
    assert client.post("/exercises", json=payload).json()["image_url"] == "https://cdn.ejemplo.com/remo.jpg"


def test_imagen_con_esquema_invalido(client):
    payload = {"name": "Remo", "muscular_group": "espalda", "primary_muscles": ["dorsales"], "image_url": "javascript:alert(1)"}
    assert client.post("/exercises", json=payload).status_code == 422


def test_subir_imagen_y_servirla(client, auth_admin):
    response = client.put("/exercises/1/image", files={"file": ("foto.png", PNG, "image/png")}, headers=auth_admin)
    assert response.status_code == 200
    url = response.json()["image_url"]
    assert url.startswith("/media/exercises/exercise-1-") and url.endswith(".png")
    assert client.get(url).content == PNG

    # Reemplazarla borra el archivo anterior
    nueva = client.put("/exercises/1/image", files={"file": ("f.jpg", JPG, "image/jpeg")}, headers=auth_admin)
    assert nueva.json()["image_url"].endswith(".jpg")
    assert client.get(url).status_code == 404


def test_subir_archivo_que_no_es_imagen(client, auth_admin):
    # Extensión y content-type mienten: se valida el contenido
    files = {"file": ("foto.png", b"<script>alert(1)</script>", "image/png")}
    assert client.put("/exercises/1/image", files=files, headers=auth_admin).status_code == 422


def test_imagen_demasiado_grande(client, auth_admin):
    files = {"file": ("big.png", PNG + b"\x00" * (2 * 1024 * 1024), "image/png")}
    assert client.put("/exercises/1/image", files=files, headers=auth_admin).status_code == 413


def test_solo_admin_sube_imagenes(client, auth_profesor):
    files = {"file": ("foto.png", PNG, "image/png")}
    assert client.put("/exercises/1/image", files=files).status_code == 403  # gym_owner
    assert client.put("/exercises/1/image", files=files, headers=auth_profesor).status_code == 403


def test_borrar_imagen(client, auth_admin):
    url = client.put("/exercises/1/image", files={"file": ("f.png", PNG, "image/png")}, headers=auth_admin).json()["image_url"]
    response = client.delete("/exercises/1/image", headers=auth_admin)
    assert response.json()["image_url"] is None
    assert client.get(url).status_code == 404


def test_rutina_trae_la_imagen_del_ejercicio(client, auth_admin):
    client.patch("/exercises/1", json={"video_url": "https://youtu.be/dQw4w9WgXcQ"}, headers=auth_admin)
    rutina = client.post("/routines", json={"user_id": 3, "date_generated": "2026-12-16"}).json()
    client.post(f"/routines/{rutina['id']}/exercises",
                json={"exercise_id": 1, "day": "lunes", "sets": 3, "repetitions": "10", "position": 1, "rest": 60})
    detalle = client.get(f"/routines/{rutina['id']}").json()
    assert detalle["exercises"][0]["exercise"]["video_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


# --- Músculos (mapa muscular) ---

def test_crear_con_musculos(client):
    payload = {"name": "Fondos", "muscular_group": "pecho",
               "primary_muscles": ["pecho", "triceps", "pecho"], "secondary_muscles": ["hombros"]}
    body = client.post("/exercises", json=payload).json()
    assert body["primary_muscles"] == ["pecho", "triceps"]  # sin repetidos
    assert body["secondary_muscles"] == ["hombros"]


def test_ejercicio_sin_musculos_devuelve_listas_vacias(client):
    body = client.get("/exercises/1").json()
    assert body["primary_muscles"] == [] and body["secondary_muscles"] == []


def test_musculo_invalido_es_422(client, auth_admin):
    response = client.patch("/exercises/1", json={"primary_muscles": ["pectorales"]}, headers=auth_admin)
    assert response.status_code == 422


def test_admin_edita_y_vacia_musculos(client, auth_admin):
    r = client.patch("/exercises/1", json={"primary_muscles": ["pecho"], "secondary_muscles": ["triceps", "hombros"]},
                     headers=auth_admin)
    assert r.json()["secondary_muscles"] == ["triceps", "hombros"]
    r = client.patch("/exercises/1", json={"secondary_muscles": []}, headers=auth_admin)
    assert r.json()["secondary_muscles"] == [] and r.json()["primary_muscles"] == ["pecho"]
