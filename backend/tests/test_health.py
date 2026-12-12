"""Pruebas del endpoint de salud y del esqueleto de la API."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_raiz_devuelve_informacion_del_servicio() -> None:
    """GET / responde con el nombre y la version de la aplicacion."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["app"] == "GlobeGuide AI"
    assert data["api"] == "/api"


def test_health_devuelve_200_y_campos_esperados() -> None:
    """GET /api/health responde 200 con la forma de datos acordada."""
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    for campo in ("status", "database", "vector_store", "memory", "llm", "version"):
        assert campo in data, f"falta el campo '{campo}' en la respuesta"

    assert data["status"] in {"ok", "degraded"}
    assert isinstance(data["database"], bool)
    assert isinstance(data["vector_store"], bool)
    assert isinstance(data["memory"], bool)
    assert isinstance(data["llm"], bool)


def test_health_consulta_la_base_de_datos_real() -> None:
    """La base de datos conectada debe responder correctamente."""
    response = client.get("/api/health")
    assert response.json()["database"] is True, "la base de datos no responde"


def test_pgvector_esta_instalado() -> None:
    """La extension pgvector debe estar activa en la base de datos."""
    response = client.get("/api/health")
    assert response.json()["pgvector"] is True


def test_alias_health_en_la_raiz() -> None:
    """GET /health funciona como sonda de vida del servicio."""
    response = client.get("/health")
    assert response.status_code == 200
    assert "status" in response.json()


def test_liveness_no_consulta_dependencias() -> None:
    """GET /livez responde al instante, sin tocar base ni modelo."""
    response = client.get("/livez")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_openapi_documenta_el_endpoint_de_salud() -> None:
    """El esquema OpenAPI incluye /api/health."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]


def test_ruta_inexistente_devuelve_404() -> None:
    """Una ruta desconocida devuelve 404, no un 500."""
    response = client.get("/api/no-existe")
    assert response.status_code == 404
