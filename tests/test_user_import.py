"""Importar socios desde Excel o CSV (POST /users/import)."""
import datetime as dt
import io

from openpyxl import Workbook


def _xlsx(rows: list[list]) -> bytes:
    wb = Workbook()
    for r in rows:
        wb.active.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _subir(client, nombre, contenido, headers=None):
    return client.post("/users/import", files={"file": (nombre, contenido)}, headers=headers or {})


def test_plantilla_descarga_un_excel(client):
    res = client.get("/users/import/template")
    assert res.status_code == 200
    assert res.content[:2] == b"PK"  # .xlsx es un zip


def test_importa_socios_con_pago(client):
    vence = dt.date.today() + dt.timedelta(days=20)
    contenido = _xlsx([
        ["Nombre", "Apellido", "DNI", "Email", "Teléfono", "Monto cuota", "Vence"],
        ["Martina", "Ríos", 40111222, "martina@ejemplo.com", "1155550001", 28000, vence],
        ["Lucas", "Ferreyra", "40.111.333", "lucas@ejemplo.com", None, None, None],
    ])
    res = _subir(client, "socios.xlsx", contenido)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created"] == 2 and body["payments"] == 1 and body["skipped"] == []

    socios = {u["email"]: u for u in client.get("/users?rol=cliente").json()}
    assert socios["martina@ejemplo.com"]["state"] == "habilitado_entrenar"
    assert socios["lucas@ejemplo.com"]["dni"] == "40111333"
    assert socios["lucas@ejemplo.com"]["phone"] is None
    # contraseña inicial: Gym + DNI
    login = client.post("/auth/login", data={"username": "lucas@ejemplo.com", "password": "Gym40111333"})
    assert login.status_code == 200


def test_csv_con_punto_y_coma_y_sinonimos(client):
    contenido = "nombre;apellidos;documento;correo;celular;cuota;vencimiento\n" \
                "Sofía;Benítez;40222333;sofia@ejemplo.com;1155550002;28.000;31/12/2026\n"
    res = _subir(client, "socios.csv", contenido.encode("utf-8"))
    assert res.status_code == 200, res.text
    assert res.json()["created"] == 1 and res.json()["payments"] == 1
    pago = next(p for p in client.get("/payment").json() if p["amount"] in ("28000.00", "28000"))
    assert pago["expiration_date"].startswith("2026-12-31")


def test_saltea_repetidos_y_errores(client):
    contenido = _xlsx([
        ["Nombre", "Apellido", "DNI", "Email"],
        ["Repetido", "Existente", "40333444", "cliente@gymsass.com"],   # email ya usado (conftest)
        ["Okey", "Socio", "40333555", "ok@ejemplo.com"],
        ["Okey", "Doble", "40333555", "otro@ejemplo.com"],               # DNI repetido en la planilla
        ["Al", "Corto", "40333666", "corto@ejemplo.com"],              # nombre de 2 letras
    ])
    body = _subir(client, "socios.xlsx", contenido).json()
    assert body["created"] == 1
    assert [s["row"] for s in body["skipped"]] == [2, 4, 5]


def test_faltan_columnas_da_422(client):
    res = _subir(client, "socios.xlsx", _xlsx([["Nombre", "Email"], ["Ana", "ana@ejemplo.com"]]))
    assert res.status_code == 422
    assert "Apellido" in res.json()["detail"] and "DNI" in res.json()["detail"]


def test_formato_no_soportado(client):
    assert _subir(client, "socios.pdf", b"%PDF").status_code == 422


def test_solo_el_duenio_importa(client, auth_profesor):
    res = _subir(client, "socios.csv", b"nombre,apellido,dni,email\n", auth_profesor)
    assert res.status_code == 403
