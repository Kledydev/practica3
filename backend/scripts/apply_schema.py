"""Aplica `database/schema.sql` a la base de datos configurada.

En Windows no hay `psql` por defecto, asi que el script usa psycopg.
Uso:  python scripts/apply_schema.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg

BACKEND_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BACKEND_DIR.parent / "database" / "schema.sql"

# Permite ejecutar el script sin definir la variable a mano:
# si no existe en el entorno, se lee de backend/.env.
if "DATABASE_URL" not in os.environ:
    sys.path.insert(0, str(BACKEND_DIR))
    from app.core.config import settings  # noqa: E402

    os.environ["DATABASE_URL"] = settings.database_url


def main() -> int:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("ERROR: falta la variable de entorno DATABASE_URL")
        return 1

    if not SCHEMA_PATH.exists():
        print(f"ERROR: no se encuentra {SCHEMA_PATH}")
        return 1

    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    print(f"Aplicando {SCHEMA_PATH.name} ({len(sql)} caracteres)...")

    try:
        with psycopg.connect(dsn, connect_timeout=30, autocommit=True) as conn:
            conn.execute(sql)
    except Exception as exc:
        print(f"ERROR al aplicar el esquema: {type(exc).__name__}: {exc}")
        return 1

    # Verificacion: listar las tablas resultantes.
    with psycopg.connect(dsn, connect_timeout=30) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
            tables = [r[0] for r in cur.fetchall()]

    print("Tablas en el esquema public:")
    for table in tables:
        print(f"  - {table}")
    print("OK: schema aplicado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
