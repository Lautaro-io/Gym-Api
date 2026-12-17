"""Lectura de planillas (Excel .xlsx o CSV) para importar socios.

Los encabezados se normalizan (minúsculas, sin tildes ni espacios) y se aceptan sinónimos comunes,
así sirve la planilla que el gimnasio ya usa sin renombrar columnas.
"""
import csv
import datetime as dt
import io
import unicodedata

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 300

# columna canónica -> encabezados aceptados (ya normalizados)
COLUMNS = {
    "name": {"nombre", "nombres", "name"},
    "lastname": {"apellido", "apellidos", "lastname"},
    "dni": {"dni", "documento", "nrodocumento", "numerodocumento"},
    "email": {"email", "mail", "correo", "correoelectronico", "e-mail"},
    "phone": {"telefono", "celular", "tel", "movil", "whatsapp", "phone"},
    "amount": {"monto", "cuota", "importe", "montocuota", "valorcuota"},
    "expiration": {"vence", "vencimiento", "fechavencimiento", "vencecuota", "proximovencimiento"},
}
TEMPLATE_HEADERS = ["Nombre", "Apellido", "DNI", "Email", "Teléfono", "Monto cuota", "Vence"]


def _norm(text: object) -> str:
    s = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return "".join(ch for ch in s.lower() if ch.isalnum() or ch == "-")


def _canonical(header: object) -> str | None:
    key = _norm(header)
    return next((col for col, names in COLUMNS.items() if key in names), None)


def _cell(value: object) -> object:
    if isinstance(value, float) and value.is_integer():
        return int(value)  # Excel guarda el DNI 30123456 como 30123456.0
    if isinstance(value, str):
        return value.strip()
    return value


def read_rows(filename: str, content: bytes) -> list[dict]:
    """Filas como dicts con las columnas canónicas. Cada fila trae `_row` (su número en la planilla)."""
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="El archivo supera los 2 MB")
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        try:
            sheet = load_workbook(io.BytesIO(content), read_only=True, data_only=True).active
            raw = [list(r) for r in sheet.iter_rows(values_only=True)]
        except Exception:
            raise HTTPException(status_code=422, detail="No se pudo leer el Excel. Guardalo como .xlsx y probá de nuevo.")
    elif name.endswith(".csv"):
        text = content.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        raw = [r for r in csv.reader(io.StringIO(text), dialect)]
    else:
        raise HTTPException(status_code=422, detail="Subí un archivo .xlsx (Excel) o .csv")

    raw = [r for r in raw if any(c not in (None, "") for c in r)]
    if not raw:
        raise HTTPException(status_code=422, detail="La planilla está vacía")
    headers = [_canonical(h) for h in raw[0]]
    missing = {"name", "lastname", "dni", "email"} - set(headers)
    if missing:
        nice = {"name": "Nombre", "lastname": "Apellido", "dni": "DNI", "email": "Email"}
        raise HTTPException(status_code=422, detail="Faltan columnas: " + ", ".join(nice[m] for m in sorted(missing)))
    body = raw[1:]
    if len(body) > MAX_ROWS:
        raise HTTPException(status_code=422, detail=f"Máximo {MAX_ROWS} socios por archivo; dividí la planilla")
    rows = []
    for i, values in enumerate(body, start=2):
        row = {"_row": i}
        for col, value in zip(headers, values):
            if col:
                row[col] = _cell(value)
        rows.append(row)
    return rows


def parse_date(value: object) -> dt.date | None:
    """Fecha de Excel (date/datetime) o texto dd/mm/aaaa, dd-mm-aaaa o aaaa-mm-dd."""
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"La fecha de vencimiento «{text}» no se entiende (usá dd/mm/aaaa)")


def template_xlsx() -> bytes:
    """Planilla modelo con los encabezados y dos filas de ejemplo."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Socios"
    ws.append(TEMPLATE_HEADERS)
    ws.append(["Martina", "Ríos", "30123456", "martina@ejemplo.com", "1155550001", 28000, dt.date.today() + dt.timedelta(days=20)])
    ws.append(["Lucas", "Ferreyra", "31234567", "lucas@ejemplo.com", "", "", ""])
    for col, width in zip("ABCDEFG", (16, 16, 12, 28, 14, 14, 14)):
        ws.column_dimensions[col].width = width
    for cell in ws["G"][1:]:
        cell.number_format = "DD/MM/YYYY"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
