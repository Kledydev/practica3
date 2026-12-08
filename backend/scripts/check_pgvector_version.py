"""Consulta la version de la extension pgvector disponible en el servidor."""
import os

import psycopg

with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=20) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT name, default_version, installed_version "
            "FROM pg_available_extensions WHERE name = 'vector'"
        )
        for row in cur.fetchall():
            print("extension vector ->", row)
        cur.execute("SELECT version()")
        print("server:", cur.fetchone()[0])
