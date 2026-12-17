"""Copia todos los datos de la base vieja de SQL Server a PostgreSQL (uso único, en local).

Requiere `pyodbc` (no está en requirements.txt) y dos URLs en .env:
    MSSQL_URL     la base de SQL Server de origen
    DATABASE_URL  la base de PostgreSQL de destino, ya migrada (`alembic upgrade head`) y vacía

    python scripts/copy_mssql_to_postgres.py            # copia
    python scripts/copy_mssql_to_postgres.py --dry-run  # solo cuenta filas

Copia tabla por tabla respetando las claves foráneas, conserva los ids y al final ajusta las
secuencias de Postgres para que los próximos ids sigan desde el máximo copiado.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from sqlalchemy import create_engine, func, select, text

load_dotenv()

from db import Base  # noqa: E402
import models  # noqa: E402,F401  (registra las tablas en Base.metadata)

ORDER = ["gym", "user", "exercise", "sport_profile", "routine", "routine_exercise", "payment"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    src_url, dst_url = os.getenv("MSSQL_URL"), os.getenv("DATABASE_URL")
    if not src_url or not dst_url or not dst_url.startswith("postgresql"):
        sys.exit("Faltan MSSQL_URL (origen) o DATABASE_URL de PostgreSQL (destino) en .env")
    src, dst = create_engine(src_url), create_engine(dst_url)
    tables = Base.metadata.tables

    with src.connect() as s, dst.begin() as d:
        for name in ORDER:
            table = tables[name]
            existing = d.execute(select(func.count()).select_from(table)).scalar_one()
            if existing and not args.dry_run:
                sys.exit(f"La tabla {name} de destino ya tiene {existing} filas: el destino tiene que estar vacío.")
            rows = [dict(r._mapping) for r in s.execute(select(table).order_by(table.c.id))]
            print(f"{name:18} {len(rows):5} filas")
            if rows and not args.dry_run:
                d.execute(table.insert(), rows)
        if not args.dry_run:
            for name in ORDER:
                d.execute(text(
                    f"SELECT setval(pg_get_serial_sequence('\"{name}\"', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM \"{name}\"), 1), "
                    f"(SELECT MAX(id) FROM \"{name}\") IS NOT NULL)"
                ))
    print("Listo." if not args.dry_run else "Dry run: no se copió nada.")


if __name__ == "__main__":
    main()
