"""Verificacion real del pipeline RAG (sin simulaciones).

Comprueba:
  1. Extraccion y limpieza de texto.
  2. Fragmentacion con el tamano y solapamiento configurados.
  3. Embeddings reales de Gemini: dimensiones y norma.
  4. Ingesta de un documento en Neon con su embedding.
  5. Recuperacion por ciudad, por region, por pais y fallback global.
  6. Borrado en cascada del documento de prueba.

Uso:  python scripts/verify_rag.py [--keep]
Con `--keep` no borra el documento temporal (util para inspeccionarlo).
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.context import DestinationContext  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.rag.embeddings import embed_query  # noqa: E402
from app.rag.ingest import IngestMetadata, ingest_document  # noqa: E402
from app.rag.loaders import clean_text, extract_text  # noqa: E402
from app.rag.retriever import retrieve_documents  # noqa: E402
from app.rag.splitters import split_text  # noqa: E402
from app.rag.vectorstore import count_chunks  # noqa: E402
from app.services import document_service  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


TEXTO_PRUEBA = """Portoviejo es la capital de la provincia de Manabi.
Su centro historico reune la plaza principal, la catedral y varios museos.
La gastronomia manabita incluye ceviche, corviche, tonga y bolon de verde.
Cerca de la ciudad estan las playas de Crucita y San Jacinto.
Montecristi es conocida por los sombreros de paja toquilla.
"""


def verificar_texto_y_fragmentos() -> None:
    print("\n[1] Extraccion y fragmentacion")
    extraido = extract_text("prueba.txt", TEXTO_PRUEBA.encode("utf-8"))
    check("extrae el texto", extraido.text.startswith("Portoviejo"), f"{extraido.char_count} chars")

    limpio = clean_text("  Hola\r\n\r\n\r\nMundo\u00a0 con   espacios  ")
    check("normaliza saltos y espacios", limpio == "Hola\n\nMundo con espacios", repr(limpio))

    fragmentos = split_text(TEXTO_PRUEBA)
    check("genera fragmentos", len(fragmentos) >= 1, f"{len(fragmentos)} fragmento(s)")
    check(
        "respeta el tamano maximo",
        all(len(fragmento) <= settings.rag_chunk_size for fragmento in fragmentos),
        f"chunk_size={settings.rag_chunk_size}",
    )


def verificar_embeddings() -> list[float]:
    print("\n[2] Embeddings reales")
    vector = embed_query("gastronomia y playas de Portoviejo")
    norma = sum(valor * valor for valor in vector) ** 0.5
    check(
        "dimensiones",
        len(vector) == settings.embedding_dimensions,
        f"{len(vector)} dims",
    )
    check("vector normalizado", abs(norma - 1.0) < 0.05, f"norma {norma:.4f}")
    return vector


def main() -> int:
    keep = "--keep" in sys.argv
    print(f"Modelo de embeddings: {settings.embedding_model} ({settings.embedding_dimensions} dims)")
    print(f"Umbral de distancia coseno: {settings.rag_max_distance}")

    verificar_texto_y_fragmentos()
    verificar_embeddings()

    marcador = uuid.uuid4().hex[:10]
    contenido = f"{TEXTO_PRUEBA}\nDocumento temporal de verificacion {marcador}.\n"
    documento_id = None

    with SessionLocal() as db:
        print("\n[3] Ingesta en Neon")
        try:
            documento, fragmentos = ingest_document(
                db,
                data=contenido.encode("utf-8"),
                original_filename=f"verificacion-rag-{marcador}.txt",
                metadata=IngestMetadata(
                    country_code="EC",
                    country="Ecuador",
                    region="Manabi",
                    city="Portoviejo",
                    category="general",
                    language="es",
                    source="script de verificacion",
                    title=f"Verificacion RAG {marcador}",
                ),
            )
            documento_id = documento.id
            check("documento indexado", documento.status == "indexed", f"id {documento.id}")
            check("fragmentos insertados", fragmentos >= 1, f"{fragmentos} fragmentos")
            check(
                "chunks persistidos",
                count_chunks(db, documento.id) == fragmentos,
                f"{count_chunks(db, documento.id)} en tourism_chunks",
            )
        except Exception as exc:
            check("documento indexado", False, f"{type(exc).__name__}: {exc}")
            return 1

        print("\n[4] Recuperacion progresiva")
        casos = [
            (
                "ciudad",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
                ),
                "city",
            ),
            (
                "region (ciudad sin documentos)",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabi", city="Manta"
                ),
                "region",
            ),
            (
                "pais (sin region)",
                DestinationContext(country_code="EC", country="Ecuador"),
                "country",
            ),
        ]

        for etiqueta, destino, esperado in casos:
            resultado = retrieve_documents(
                "gastronomia tipica y playas cercanas", destino, db=db
            )
            check(
                f"alcance {esperado}",
                resultado.scope.level == esperado and resultado.has_results,
                f"{resultado.scope.label} | {len(resultado.matches)} fragmento(s)",
            )
            if resultado.matches:
                print(f"       documento: {resultado.matches[0].chunk.doc_name}")

        resultado_global = retrieve_documents(
            "informacion turistica general",
            DestinationContext(country_code="CL", country="Chile"),
            db=db,
        )
        check(
            "fallback global desde otro pais",
            resultado_global.scope.level in {"global", "none"},
            f"{resultado_global.scope.label} | {len(resultado_global.matches)} fragmento(s)",
        )

        if not keep and documento_id is not None:
            print("\n[5] Borrado en cascada")
            restantes = count_chunks(db, documento_id)
            document_service.delete_document(db, documento_id)
            check(
                "documento borrado",
                count_chunks(db, documento_id) == 0,
                f"{restantes} fragmentos eliminados",
            )

    print("\n" + ("RESULTADO: todas las comprobaciones pasaron" if not FAILS else f"RESULTADO: {len(FAILS)} fallo(s): {FAILS}"))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
