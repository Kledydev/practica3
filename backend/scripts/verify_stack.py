"""Verificacion de la cadena completa del backend.

Comprueba, en este orden:
  1. La configuracion se lee desde .env
  2. La conexion a Postgres funciona
  3. Se puede activar la extension pgvector
  4. El checkpointer de LangGraph crea sus tablas
  5. Se puede guardar y recuperar un checkpoint (memoria real)

Uso:  python scripts/verify_stack.py
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langgraph.checkpoint.postgres import PostgresSaver  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402

FAILS: list[str] = []


def step(n: int, title: str) -> None:
    print(f"\n[{n}] {title}")
    print("-" * 60)


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


step(1, "Configuracion leida desde .env")
check("DATABASE_URL presente", bool(settings.database_url),
      settings.database_url.split("@")[-1][:50])
check("GOOGLE_API_KEY presente", bool(settings.google_api_key),
      f"termina en ...{(settings.google_api_key or '')[-6:]}")
check("LLM_MODEL", settings.llm_model == "gemini-3.5-flash-lite", settings.llm_model)
check("EMBEDDING_MODEL", settings.embedding_model == "gemini-embedding-2", settings.embedding_model)
check("EMBEDDING_DIMENSIONS", settings.embedding_dimensions == 768, str(settings.embedding_dimensions))
check("SECRET_KEY >= 32 caracteres", len(settings.secret_key) >= 32, f"{len(settings.secret_key)} chars")

step(2, "Conexion a Postgres")
try:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
        check("conexion establecida", True)
except Exception as exc:
    check("conexion establecida", False, f"{type(exc).__name__}: {exc}")

step(3, "Extension pgvector")
db = SessionLocal()
try:
    db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    db.commit()
    db.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    version = db.execute(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    ).scalar()
    check("pgvector activa", version is not None, f"version {version}")
except Exception as exc:
    check("pgvector activa", False, f"{type(exc).__name__}: {exc}")
finally:
    db.close()

step(4, "Tablas del checkpointer de LangGraph")
try:
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        saver.setup()
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name LIKE 'checkpoint%' "
                    "ORDER BY table_name"
                )
            ).fetchall()
        names = [r[0] for r in rows]
        check("tablas de checkpoints creadas", len(names) >= 2, ", ".join(names))
except Exception as exc:
    check("tablas de checkpoints creadas", False, f"{type(exc).__name__}: {exc}")

step(5, "Escritura y lectura de un checkpoint (memoria persistente)")
thread_id = f"verify-{uuid.uuid4()}"
try:
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        # `put()` hace configurable.pop("checkpoint_ns") SIN valor por defecto
        # (a diferencia de get_tuple(), que si lo tolera), por eso el
        # namespace debe enviarse siempre. LangGraph lo gestiona solo cuando
        # el agente invoca al grafo, pero al usar el saver directamente hay
        # que incluirlo.
        config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
        saved = saver.put(
            config,
            {
                "v": 1,
                "ts": "2026-12-08T00:00:00Z",
                "id": "chk_verify",
                "channel_values": {"messages": []},
                "channel_versions": {},
                "versions_seen": {},
            },
            {"source": "verify", "step": 0},
            {},
        )
        check("checkpoint guardado en Postgres", True, f"thread_id={thread_id}")
        tup = saver.get_tuple(config)
        check("checkpoint recuperable", tup is not None and tup.checkpoint["id"] == "chk_verify")
        check(
            "config de retorno con checkpoint_id",
            saved["configurable"].get("checkpoint_id") == "chk_verify",
        )
except Exception as exc:
    check("checkpoint guardado en Postgres", False, f"{type(exc).__name__}: {exc}")

print("\n" + "=" * 60)
if FAILS:
    print(f"RESULTADO: {len(FAILS)} comprobacion(es) fallida(s):")
    for f in FAILS:
        print(f"  - {f}")
    sys.exit(1)
print("RESULTADO: toda la pila verificada")
