"""Carga los documentos de ejemplo en la base de conocimientos.

Uso:  python scripts/ingest_sample_docs.py

Los archivos de `backend/sample_docs/` son material academico de ejemplo,
con informacion general contrastable y sin datos inventados de horarios,
precios ni telefonos. El script es idempotente: el SHA-256 evita duplicar
documentos ya indexados.
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.exceptions import ConflictError, GlobeGuideError  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.rag.ingest import IngestMetadata, ingest_document  # noqa: E402

setup_logging()
logger = get_logger(__name__)

SAMPLE_DOCS_DIR = BACKEND_DIR / "sample_docs"

# Metadatos de cada archivo. La jerarquia permite probar el fallback
# progresivo: ciudad (Portoviejo), region (Manabi) y pais (Ecuador).
SAMPLE_DOCS: dict[str, IngestMetadata] = {
    "portoviejo.md": IngestMetadata(
        country_code="EC",
        country="Ecuador",
        region="Manabi",
        city="Portoviejo",
        category="general",
        language="es",
        source="material academico de ejemplo",
        title="Portoviejo, capital de Manabi",
    ),
    "manabi.md": IngestMetadata(
        country_code="EC",
        country="Ecuador",
        region="Manabi",
        category="naturaleza",
        language="es",
        source="material academico de ejemplo",
        title="Manabi: costa, naturaleza y cultura",
    ),
    "ecuador.md": IngestMetadata(
        country_code="EC",
        country="Ecuador",
        category="general",
        language="es",
        source="material academico de ejemplo",
        title="Ecuador: guia general de viaje",
    ),
}


def ingest_samples(db: Session) -> dict[str, str]:
    """Indexa todos los documentos de ejemplo y devuelve un resumen."""
    resultados: dict[str, str] = {}

    for nombre, metadata in SAMPLE_DOCS.items():
        ruta = SAMPLE_DOCS_DIR / nombre
        if not ruta.exists():
            resultados[nombre] = "falta el archivo"
            continue

        try:
            documento, fragmentos = ingest_document(
                db,
                data=ruta.read_bytes(),
                original_filename=nombre,
                metadata=metadata,
            )
            resultados[nombre] = (
                f"indexado: {documento.id} ({fragmentos} fragmentos)"
            )
        except ConflictError:
            resultados[nombre] = "ya estaba indexado (sin cambios)"
        except GlobeGuideError as exc:
            resultados[nombre] = f"error: {exc.message}"
        except Exception as exc:  # pragma: no cover - defensa
            resultados[nombre] = f"error inesperado: {type(exc).__name__}: {exc}"

    return resultados


def main() -> int:
    print("Documentos de ejemplo disponibles en:", SAMPLE_DOCS_DIR)
    with SessionLocal() as db:
        resultados = ingest_samples(db)

    fallos = 0
    for nombre, estado in resultados.items():
        print(f"  {nombre}: {estado}")
        if estado.startswith("error") or estado.startswith("falta"):
            fallos += 1

    print(f"\nRESULTADO: {len(resultados) - fallos}/{len(resultados)} correctos")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
