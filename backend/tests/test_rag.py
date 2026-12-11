"""Pruebas del pipeline RAG y de la recuperacion progresiva.

Las pruebas de fragmentacion, extraccion y fuentes son locales. La prueba de
ingesta con embeddings reales esta marcada con `network` porque consume la
API de Gemini.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import delete

from app.agents.context import DestinationContext
from app.agents.prompts import TOURIST_SYSTEM_PROMPT
from app.agents.tourist_agent import AgentResult, ToolCallTrace
from app.core.config import settings
from app.core.exceptions import ValidationError
from app.database.session import SessionLocal
from app.models.document import Document
from app.models.tourism_chunk import TourismChunk
from app.rag.loaders import clean_text, extract_text, is_supported, sha256_hex
from app.rag.retriever import build_scopes, retrieve_documents
from app.rag.splitters import split_text
from app.tools.documents import parse_rag_sources
from app.tools.registry import get_tool_names


def _vector() -> list[float]:
    """Vector unitario determinista de la dimension configurada."""
    return [1.0] + [0.0] * (settings.embedding_dimensions - 1)


# --- Extraccion y limpieza -------------------------------------------------

def test_extensiones_soportadas() -> None:
    assert is_supported("guia.pdf")
    assert is_supported("guia.TXT")
    assert is_supported("guia.md")
    assert not is_supported("guia.docx")
    assert not is_supported(None)


def test_extrae_texto_txt_y_normaliza() -> None:
    extraido = extract_text(
        "prueba.txt",
        "  Portoviejo\r\n\r\n\r\n  es   la capital  ".encode("utf-8"),
    )
    assert extraido.text == "Portoviejo\n\nes la capital"
    assert extraido.page_count is None


def test_rechaza_extension_no_soportada() -> None:
    with pytest.raises(ValidationError) as exc:
        extract_text("prueba.docx", b"contenido")
    assert exc.value.code == "unsupported_file_type"


def test_rechaza_pdf_con_firma_invalida() -> None:
    with pytest.raises(ValidationError) as exc:
        extract_text("prueba.pdf", b"no soy un pdf")
    assert exc.value.code == "invalid_pdf_signature"


def test_rechaza_documento_vacio() -> None:
    with pytest.raises(ValidationError) as exc:
        extract_text("vacio.txt", b"   \n\n  ")
    assert exc.value.code == "empty_document"


def test_clean_text_conserva_tildes() -> None:
    assert "Manabí" in clean_text("Manabí")


def test_sha256_es_estable() -> None:
    assert sha256_hex(b"abc") == sha256_hex(b"abc")
    assert sha256_hex(b"abc") != sha256_hex(b"abd")


# --- Fragmentacion --------------------------------------------------------

def test_fragmenta_respetando_tamano_y_solapamiento() -> None:
    texto = ("Parrafo de prueba con informacion turistica. " * 80).strip()
    fragmentos = split_text(texto, chunk_size=200, chunk_overlap=40)

    assert len(fragmentos) > 1
    assert all(len(fragmento) <= 200 for fragmento in fragmentos)
    assert all(fragmento.strip() for fragmento in fragmentos)


def test_fragmentacion_rechaza_solapamiento_invalido() -> None:
    with pytest.raises(ValueError):
        split_text("texto", chunk_size=100, chunk_overlap=100)


# --- Herramientas y fuentes ----------------------------------------------

def test_herramienta_rag_registrada() -> None:
    nombres = get_tool_names()
    assert "buscar_documentos" in nombres
    assert "consultar_clima" in nombres


def test_prompt_indica_usar_la_base_de_conocimientos() -> None:
    assert "buscar_documentos" in TOURIST_SYSTEM_PROMPT
    assert "alcance" in TOURIST_SYSTEM_PROMPT.lower()


def test_to_sources_incluye_rag_y_no_duplica_la_herramienta() -> None:
    resultado = AgentResult(
        content="respuesta",
        tool_calls=[
            ToolCallTrace(
                name="buscar_documentos",
                input={"consulta": "playas"},
                output="fragmentos...",
            ),
            ToolCallTrace(
                name="consultar_clima",
                input={"ciudad": "Portoviejo"},
                output="soleado",
            ),
        ],
        rag_sources=[
            {
                "kind": "rag",
                "title": "Portoviejo, capital de Manabi",
                "detail": "texto",
                "url": None,
            }
        ],
    )
    fuentes = resultado.to_sources()

    assert any(fuente["kind"] == "rag" for fuente in fuentes)
    assert not any(fuente.get("tool_name") == "buscar_documentos" for fuente in fuentes)
    assert any(fuente.get("tool_name") == "consultar_clima" for fuente in fuentes)


SALIDA_RAG = """Documentos recuperados de la base de conocimientos (1 fragmentos).
Alcance: ciudad: Portoviejo, Manabi, Ecuador.

--- Fragmento 1 ---
Documento: Portoviejo, capital de Manabi (id: 123e4567-e89b-12d3-a456-426614174000)
Ubicacion: Portoviejo, Manabi, Ecuador
Categoria: gastronomia | Idioma: es
Similitud: 0.82

La cocina manabita incluye ceviche, corviche y tonga.

La informacion recuperada corresponde al alcance ciudad: Portoviejo."""


def test_parsea_fuentes_rag_del_texto_de_la_herramienta() -> None:
    fuentes = parse_rag_sources(SALIDA_RAG)

    assert len(fuentes) == 1
    fuente = fuentes[0]
    assert fuente["kind"] == "rag"
    assert fuente["title"] == "Portoviejo, capital de Manabi"
    assert fuente["document_id"] == "123e4567-e89b-12d3-a456-426614174000"
    assert fuente["location"] == "Portoviejo, Manabi, Ecuador"
    assert fuente["category"] == "gastronomia"
    assert fuente["similarity"] == 0.82
    assert "ceviche" in fuente["detail"]


def test_to_sources_reconstruye_rag_si_el_contextvar_no_sobrevive() -> None:
    resultado = AgentResult(
        content="respuesta",
        tool_calls=[
            ToolCallTrace(
                name="buscar_documentos",
                input={"consulta": "platos"},
                output=SALIDA_RAG,
            )
        ],
        rag_sources=[],
    )
    fuentes = resultado.to_sources()
    assert len(fuentes) == 1
    assert fuentes[0]["kind"] == "rag"


# --- Alcances -------------------------------------------------------------

def test_alcances_progresivos() -> None:
    destino = DestinationContext(
        country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
    )
    niveles = [scope.level for scope in build_scopes(destino)]
    assert niveles == ["city", "region", "country", "global"]


def test_alcances_sin_destino_solo_global() -> None:
    assert [scope.level for scope in build_scopes(None)] == ["global"]


# --- Recuperacion con base de datos real (sin llamar a Gemini) -----------

def test_recuperacion_progresiva_contra_postgres() -> None:
    with SessionLocal() as db:
        documento = Document(
            filename=f"prueba-{uuid.uuid4().hex}.txt",
            original_filename="prueba-rag.txt",
            title="Documento de prueba de recuperacion",
            country_code="EC",
            country="Ecuador",
            region="Manabi",
            city="Portoviejo",
            category="general",
            language="es",
            source="prueba automatizada",
            sha256=uuid.uuid4().hex * 2,
            chunk_count=1,
            status="indexed",
        )
        db.add(documento)
        db.commit()
        db.refresh(documento)

        db.add(
            TourismChunk(
                document_id=documento.id,
                content="Portoviejo tiene playas cercanas y gastronomia tipica.",
                embedding=_vector(),
                country_code="EC",
                country="Ecuador",
                region="Manabi",
                city="Portoviejo",
                category="general",
                language="es",
                doc_name=documento.title,
                source=documento.source,
                chunk_index=0,
            )
        )
        db.commit()

        vector = _vector()
        casos = [
            (
                "city",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
                ),
            ),
            (
                "city",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabí", city="Portoviejo"
                ),
            ),
            (
                "region",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabi", city="Manta"
                ),
            ),
            ("country", DestinationContext(country_code="EC", country="Ecuador")),
            ("global", DestinationContext(country_code="CL", country="Chile")),
        ]

        try:
            for nivel, destino in casos:
                resultado = retrieve_documents(
                    "playas y gastronomia",
                    destino,
                    db=db,
                    top_k=5,
                    max_distance=0.5,
                    embed_fn=lambda _: vector,
                )
                assert resultado.scope.level == nivel, resultado.scope
                assert resultado.has_results
                assert any(
                    match.chunk.document_id == documento.id
                    for match in resultado.matches
                )
                assert resultado.sources
                assert resultado.sources[0]["kind"] == "rag"
        finally:
            db.execute(
                delete(TourismChunk).where(TourismChunk.document_id == documento.id)
            )
            db.execute(delete(Document).where(Document.id == documento.id))
            db.commit()


# --- Prueba real con embeddings de Gemini --------------------------------

@pytest.mark.network
def test_ingesta_y_recuperacion_con_embeddings_reales() -> None:
    from app.rag.ingest import IngestMetadata, ingest_document
    from app.services import document_service

    marcador = uuid.uuid4().hex[:10]
    with SessionLocal() as db:
        documento = None
        try:
            documento, fragmentos = ingest_document(
                db,
                data=(
                    "Portoviejo es la capital de Manabi. Su gastronomia incluye "
                    f"ceviche y corviche. Documento de prueba {marcador}."
                ).encode("utf-8"),
                original_filename=f"prueba-rag-{marcador}.txt",
                metadata=IngestMetadata(
                    country_code="EC",
                    country="Ecuador",
                    region="Manabi",
                    city="Portoviejo",
                    category="gastronomia",
                    title=f"Prueba RAG {marcador}",
                ),
            )
            assert documento.status == "indexed"
            assert fragmentos >= 1

            resultado = retrieve_documents(
                "que platos tipicos hay en Portoviejo",
                DestinationContext(
                    country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
                ),
                db=db,
            )
            assert resultado.scope.level == "city"
            assert resultado.has_results
            assert any(
                match.chunk.document_id == documento.id for match in resultado.matches
            )
        finally:
            if documento is not None:
                document_service.delete_document(db, documento.id)
