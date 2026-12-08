"""Comprobación de conexión a Postgres + disponibilidad de pgvector.

Uso:  python scripts/check_db.py
Lee la variable de entorno DATABASE_URL.
"""
import os
import sys

import psycopg

DSN = os.environ.get("DATABASE_URL")
if not DSN:
    print("ERROR: falta la variable de entorno DATABASE_URL")
    sys.exit(1)

# Oculta la contraseña al imprimir la DSN
masked = DSN.replace(":", ":<oculto>@", 1) if "@" in DSN else DSN
print(f"Conectando a: {masked.split('@')[-1]}")

try:
    with psycopg.connect(DSN, connect_timeout=15) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            version = cur.fetchone()[0]
            print(f"OK  PostgreSQL: {version.split(',')[0]}")

            cur.execute("SELECT current_database(), current_user")
            db, user = cur.fetchone()
            print(f"OK  base de datos: {db} | usuario: {user}")

            # ¿Existe la extensión pgvector?
            cur.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            available = cur.fetchone() is not None
            print(f"{'OK ' if available else 'NO '} pgvector disponible: {available}")

            cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            row = cur.fetchone()
            if row:
                print(f"OK  pgvector ya instalada, version {row[0]}")
            else:
                print("INFO pgvector instalada pero NO activa: se activara con CREATE EXTENSION")

            # ¿Están ya creadas las tablas de checkpoints de LangGraph?
            cur.execute(
                """
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name IN ('checkpoints', 'checkpoint_writes', 'checkpoint_migrations')
                ORDER BY table_name
                """
            )
            tables = [r[0] for r in cur.fetchall()]
            if tables:
                print(f"INFO tablas de LangGraph ya existentes: {', '.join(tables)}")
            else:
                print("INFO sin tablas de LangGraph todavia (se crean con PostgresSaver.setup())")

            cur.execute(
                """
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
                """
            )
            existing = [r[0] for r in cur.fetchall()]
            print(f"INFO tablas existentes en public: {existing if existing else '(ninguna)'}")

    print("RESULTADO: conexion verificada")
except Exception as exc:
    print(f"ERROR de conexion: {type(exc).__name__}: {exc}")
    sys.exit(1)
