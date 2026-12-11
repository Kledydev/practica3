"""Verificacion real de la memoria persistente de la FASE 8.

Comprueba:
  1. Las tablas del checkpointer existen en Neon.
  2. El agente recuerda un dato en el mismo hilo.
  3. El recuerdo sobrevive a una conexion nueva (equivale a reiniciar el
     backend: el estado esta en Postgres, no en memoria del proceso).
  4. Hilos distintos no comparten memoria (aislamiento).
  5. Borrar el hilo elimina sus checkpoints.

Uso:  python scripts/verify_memory.py
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.agents.context import DestinationContext  # noqa: E402
from app.agents.tourist_agent import run_agent  # noqa: E402
from app.memory.checkpointer import (  # noqa: E402
    _connect,
    checkpointer_session,
    delete_thread,
    ensure_checkpoint_tables,
)

FAILS: list[str] = []

DESTINO = DestinationContext(
    country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
)


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


def contar_checkpoints(thread_id: str) -> int:
    with _connect() as conn:
        fila = conn.execute(
            "SELECT count(*) AS total FROM checkpoints WHERE thread_id = %s",
            (thread_id,),
        ).fetchone()
    return int(fila["total"])


def main() -> int:
    print("[1] Tablas del checkpointer")
    ensure_checkpoint_tables()
    with _connect() as conn:
        tablas = [
            conn.execute("SELECT to_regclass(%s) AS t", (f"public.{nombre}",)).fetchone()["t"]
            for nombre in ("checkpoints", "checkpoint_blobs", "checkpoint_writes")
        ]
    check("checkpoints creadas", all(tablas), ", ".join(str(t) for t in tablas))

    hilo = str(uuid.uuid4())
    otro_hilo = str(uuid.uuid4())

    try:
        print("\n[2] El agente recuerda dentro del mismo hilo")
        with checkpointer_session() as saver:
            run_agent(
                "Me llamo Ana y mi plato favorito es el corviche. Guardalo.",
                DESTINO,
                hilo,
                saver,
            )

        print("\n[3] El recuerdo sobrevive a una conexion nueva")
        with checkpointer_session() as saver:
            resultado = run_agent(
                "Como me llamo y cual es mi plato favorito?",
                DESTINO,
                hilo,
                saver,
            )
        contenido = resultado.content.lower()
        check("recuerda el nombre", "ana" in contenido, resultado.content[:160].replace("\n", " "))
        check("recuerda el plato", "corviche" in contenido, "si")

        check("checkpoints persistidos", contar_checkpoints(hilo) > 0, f"{contar_checkpoints(hilo)} fila(s)")

        print("\n[4] Aislamiento entre hilos")
        with checkpointer_session() as saver:
            otro = run_agent("Como me llamo?", DESTINO, otro_hilo, saver)
        check(
            "el hilo nuevo no conoce el nombre",
            "ana" not in otro.content.lower(),
            otro.content[:120].replace("\n", " "),
        )

        print("\n[5] Borrado de la memoria")
        delete_thread(hilo)
        check("el hilo se borra", contar_checkpoints(hilo) == 0, f"{contar_checkpoints(hilo)} fila(s) restantes")
    finally:
        delete_thread(hilo)
        delete_thread(otro_hilo)

    print(
        "\nRESULTADO: todas las comprobaciones pasaron"
        if not FAILS
        else f"\nRESULTADO: {len(FAILS)} fallo(s): {FAILS}"
    )
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
