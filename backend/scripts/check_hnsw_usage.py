"""Comprueba que el indice HNSW se usa de verdad en las consultas de similitud.

Un indice que existe pero no se usa no sirve de nada: con pocos fragmentos
PostgreSQL puede preferir un Seq Scan, y con muchos lo cambia. Este script
muestra el plan de ejecucion real del retriever.

Uso:  python scripts/check_hnsw_usage.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text  # noqa: E402

from app.database.session import engine  # noqa: E402
from app.rag.embeddings import embed_query  # noqa: E402
from app.rag.vectorstore import count_chunks  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402


def main() -> int:
    with SessionLocal() as db:
        total = count_chunks(db)
    print(f"Fragmentos en la base: {total}")

    if total == 0:
        print("INFO: no hay fragmentos todavia, no se puede medir el plan.")
        return 0

    vector = embed_query("gastronomia y beaches de Portoviejo")
    vector_texto = "[" + ",".join(f"{v:.8f}" for v in vector) + "]"

    consulta = text(
        "EXPLAIN (ANALYZE, BUFFERS) "
        "SELECT chunk_index, doc_name FROM tourism_chunks "
        "ORDER BY embedding <=> CAST(:v AS vector) LIMIT 5"
    )

    with engine.connect() as conn:
        plan = conn.execute(consulta, {"v": vector_texto}).all()

    print("\nPlan de ejecucion:")
    for fila in plan:
        print(f"  {fila[0]}")

    texto_plan = "\n".join(fila[0] for fila in plan)
    usa_hnsw = "Index Scan using idx_tourism_chunks_embedding" in texto_plan
    usa_seq = "Seq Scan on tourism_chunks" in texto_plan

    print()
    if usa_hnsw:
        print("OK: la consulta usa el indice HNSW (idx_tourism_chunks_embedding)")
        return 0
    if usa_seq:
        print(
            "AVISO: PostgreSql eligio un Seq Scan. Con pocos fragmentos es "
            "normal (el indice HNSW solo compensa a partir de cientos o "
            "miles de vectores); no es un fallo, pero conviene saberlo."
        )
        return 0

    print("AVISO: el plan no menciona ni el indice HNSW ni un Seq Scan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
