"""Pruebas de los endpoints de la base de conocimientos.

Usan embeddings falsos para no consumir la cuota de Gemini: lo que se prueba
aqui es el contrato HTTP, la autenticacion, la validacion del archivo, la
persistencia de los fragmentos y el borrado en cascada. La calidad de los
embeddings reales se verifica en `tests/test_rag.py` (marcado `network`) y en
`scripts/verify_rag.py`.
"""
from __future__ import annotations

import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models.document import Document
from app.models.tourism_chunk import TourismChunk
from app.models.user import User

client = TestClient(app)


@pytest.fixture
def usuario() -> dict[str, str]:
    """Registra un usuario de prueba y lo borra al terminar."""
    email = f"docs-{uuid.uuid4().hex[:8]}@example.com"
    contrasena = f"Clave{secrets.token_hex(8)}9"
    respuesta = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": f"docs_{uuid.uuid4().hex[:8]}",
            "password": contrasena,
            "full_name": "Usuario de documentos",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    user_id = uuid.UUID(datos["user"]["id"])

    yield {
        "id": datos["user"]["id"],
        "token": datos["access_token"],
        "headers": {"Authorization": f"Bearer {datos['access_token']}"},
    }

    with SessionLocal() as db:
        documentos = list(
            db.execute(select(Document.id).where(Document.uploaded_by == user_id))
            .scalars()
            .all()
        )
        if documentos:
            db.execute(
                delete(TourismChunk).where(TourismChunk.document_id.in_(documentos))
            )
            db.execute(delete(Document).where(Document.id.in_(documentos)))
        db.execute(delete(User).where(User.id == user_id))
        db.commit()


@pytest.fixture
def embeddings_falsos(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustituye el modelo de embeddings por vectores unitarios fijos."""
    vector = [1.0] + [0.0] * (settings.embedding_dimensions - 1)

    def _fake(texts: list[str]) -> list[list[float]]:
        return [list(vector) for _ in texts]

    monkeypatch.setattr("app.rag.ingest.embed_documents", _fake)


def _subir(
    usuario: dict[str, str],
    nombre: str = "guia-portoviejo.txt",
    contenido: bytes = (
        "Portoviejo es la capital de Manabi. Su gastronomia incluye ceviche, "
        "corviche y tonga."
    ).encode("utf-8"),
):
    return client.post(
        "/api/documents",
        headers=usuario["headers"],
        files={"file": (nombre, contenido, "text/plain")},
        data={
            "country_code": "EC",
            "country": "Ecuador",
            "region": "Manabi",
            "city": "Portoviejo",
            "category": "gastronomia",
            "language": "es",
        },
    )


def test_subida_listado_detalle_y_borrado(usuario, embeddings_falsos) -> None:
    respuesta = _subir(usuario)
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    documento = datos["document"]
    document_id = documento["id"]

    assert documento["status"] == "indexed"
    assert documento["chunk_count"] == datos["chunks_created"]
    assert documento["city"] == "Portoviejo"

    listado = client.get("/api/documents", headers=usuario["headers"])
    assert listado.status_code == 200
    assert any(item["id"] == document_id for item in listado.json())

    detalle = client.get(f"/api/documents/{document_id}", headers=usuario["headers"])
    assert detalle.status_code == 200
    payload = detalle.json()
    assert payload["document"]["id"] == document_id
    assert len(payload["chunks"]) == datos["chunks_created"]
    assert "embedding" not in payload["chunks"][0]
    assert "Portoviejo" in payload["chunks"][0]["content"]

    with SessionLocal() as db:
        total = db.execute(
            select(TourismChunk).where(
                TourismChunk.document_id == uuid.UUID(document_id)
            )
        ).all()
        assert len(total) == datos["chunks_created"]

    borrado = client.delete(
        f"/api/documents/{document_id}", headers=usuario["headers"]
    )
    assert borrado.status_code == 204

    inexistente = client.get(
        f"/api/documents/{document_id}", headers=usuario["headers"]
    )
    assert inexistente.status_code == 404

    with SessionLocal() as db:
        restantes = db.execute(
            select(TourismChunk).where(
                TourismChunk.document_id == uuid.UUID(document_id)
            )
        ).all()
        assert restantes == []


def test_documento_duplicado_devuelve_409(usuario, embeddings_falsos) -> None:
    assert _subir(usuario).status_code == 201

    duplicado = _subir(usuario)
    assert duplicado.status_code == 409
    assert duplicado.json()["code"] == "document_already_indexed"


def test_formato_no_soportado_devuelve_422(usuario, embeddings_falsos) -> None:
    respuesta = _subir(usuario, nombre="guia.docx", contenido=b"contenido")
    assert respuesta.status_code == 422
    assert respuesta.json()["code"] == "unsupported_file_type"


def test_subida_sin_token_devuelve_401() -> None:
    respuesta = client.post(
        "/api/documents",
        files={"file": ("guia.txt", b"texto", "text/plain")},
    )
    assert respuesta.status_code == 401


def test_stats_de_la_base_de_conocimientos(usuario, embeddings_falsos) -> None:
    assert _subir(usuario).status_code == 201

    respuesta = client.get("/api/documents/stats", headers=usuario["headers"])
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["documents"] >= 1
    assert datos["chunks"] >= 1
    assert datos["by_category"]
