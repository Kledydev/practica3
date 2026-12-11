"""Pruebas del chat persistente y del aislamiento de conversaciones.

El agente se sustituye por un doble en la mayoria de las pruebas: lo que se
valida aqui es el contrato HTTP, la persistencia del historial, el titulo
automatico y que un usuario no pueda escribir en la conversacion de otro.
La memoria real de LangGraph se verifica en `scripts/verify_memory.py` y en
la prueba marcada `network` del final.
"""
from __future__ import annotations

import secrets
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.agents.tourist_agent import AgentResult, ToolCallTrace
from app.database.session import SessionLocal
from app.main import app
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User

client = TestClient(app)


def _registrar() -> dict[str, str]:
    email = f"chat-{uuid.uuid4().hex[:8]}@example.com"
    contrasena = f"Clave{secrets.token_hex(8)}9"
    respuesta = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": f"chat_{uuid.uuid4().hex[:8]}",
            "password": contrasena,
            "full_name": "Usuario de chat",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    return {
        "id": datos["user"]["id"],
        "headers": {"Authorization": f"Bearer {datos['access_token']}"},
    }


def _crear_conversacion(usuario: dict[str, str]) -> dict[str, Any]:
    respuesta = client.post(
        "/api/conversations",
        headers=usuario["headers"],
        json={
            "country_code": "EC",
            "country": "Ecuador",
            "region": "Manabi",
            "city": "Portoviejo",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


@pytest.fixture
def usuario() -> dict[str, str]:
    datos = _registrar()
    yield datos
    with SessionLocal() as db:
        db.execute(delete(User).where(User.id == uuid.UUID(datos["id"])))
        db.commit()


@pytest.fixture
def agente_falso(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustituye la llamada real a Gemini por una respuesta fija."""

    def _fake_run_agent(
        message: str,
        destination=None,
        thread_id: str | None = None,
        checkpointer=None,
    ) -> AgentResult:
        return AgentResult(
            content=f"Respuesta simulada a: {message}",
            tool_calls=[
                ToolCallTrace(
                    name="buscar_lugares",
                    input={"ciudad": "Portoviejo"},
                    output="Lugares de interes (Wikipedia)",
                )
            ],
            rag_sources=[
                {
                    "kind": "rag",
                    "title": "Portoviejo, capital de Manabi",
                    "detail": "texto",
                    "url": None,
                    "similarity": 0.8,
                    "location": "Portoviejo, Manabi, Ecuador",
                }
            ],
            scope="city",
            scope_label="ciudad: Portoviejo, Manabi, Ecuador",
        )

    monkeypatch.setattr(
        "app.api.routes.conversations.run_agent", _fake_run_agent
    )


def test_chat_guarda_historial_y_titulo(usuario, agente_falso) -> None:
    conversacion = _crear_conversacion(usuario)
    respuesta = client.post(
        f"/api/conversations/{conversacion['id']}/messages",
        headers=usuario["headers"],
        json={"content": "Que museos hay en Portoviejo?"},
    )
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["user_message"]["role"] == "user"
    assert datos["message"]["role"] == "assistant"
    assert "Que museos" in datos["message"]["content"]
    assert datos["scope"] == "city"
    assert datos["sources"][0]["kind"] == "rag"
    assert datos["tool_calls"][0]["name"] == "buscar_lugares"
    assert datos["thread_id"] == conversacion["thread_id"]

    detalle = client.get(
        f"/api/conversations/{conversacion['id']}", headers=usuario["headers"]
    )
    assert detalle.status_code == 200
    historial = detalle.json()["messages"]
    assert [m["role"] for m in historial] == ["user", "assistant"]

    # La primera pregunta da titulo a la conversacion.
    assert detalle.json()["conversation"]["title"].startswith("Que museos")


def test_chat_fuera_del_propietario_devuelve_404(usuario, agente_falso) -> None:
    conversacion = _crear_conversacion(usuario)
    intruso = _registrar()
    try:
        respuesta = client.post(
            f"/api/conversations/{conversacion['id']}/messages",
            headers=intruso["headers"],
            json={"content": "Hola"},
        )
        assert respuesta.status_code == 404
        assert respuesta.json()["code"] == "conversation_not_found"
    finally:
        with SessionLocal() as db:
            db.execute(delete(User).where(User.id == uuid.UUID(intruso["id"])))
            db.commit()


def test_chat_sin_token_devuelve_401() -> None:
    respuesta = client.post(
        f"/api/conversations/{uuid.uuid4()}/messages",
        json={"content": "Hola"},
    )
    assert respuesta.status_code == 401


def test_chat_valida_mensaje_vacio(usuario) -> None:
    conversacion = _crear_conversacion(usuario)
    respuesta = client.post(
        f"/api/conversations/{conversacion['id']}/messages",
        headers=usuario["headers"],
        json={"content": ""},
    )
    assert respuesta.status_code == 422


def test_borrar_conversacion_elimina_mensajes(usuario, agente_falso) -> None:
    conversacion = _crear_conversacion(usuario)
    assert (
        client.post(
            f"/api/conversations/{conversacion['id']}/messages",
            headers=usuario["headers"],
            json={"content": "Hola"},
        ).status_code
        == 200
    )

    borrado = client.delete(
        f"/api/conversations/{conversacion['id']}", headers=usuario["headers"]
    )
    assert borrado.status_code == 204

    with SessionLocal() as db:
        restantes = db.execute(
            select(Message).where(
                Message.conversation_id == uuid.UUID(conversacion["id"])
            )
        ).all()
    assert restantes == []


def test_renombrar_conversacion(usuario) -> None:
    conversacion = _crear_conversacion(usuario)
    respuesta = client.patch(
        f"/api/conversations/{conversacion['id']}",
        headers=usuario["headers"],
        json={"title": "Viaje a Manabi"},
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["title"] == "Viaje a Manabi"


@pytest.mark.network
def test_memoria_real_sobrevive_a_una_nueva_conexion() -> None:
    """Dos invocaciones separadas comparten el mismo hilo en Postgres."""
    from app.agents.context import DestinationContext
    from app.agents.tourist_agent import run_agent
    from app.memory.checkpointer import checkpointer_session, delete_thread

    destino = DestinationContext(
        country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
    )
    hilo = str(uuid.uuid4())

    try:
        with checkpointer_session() as saver:
            run_agent(
                "Me llamo Ana y me gusta la playa. Recuerdalo.",
                destino,
                hilo,
                saver,
            )

        # Conexion nueva: equivale a un proceso distinto del backend.
        with checkpointer_session() as saver:
            resultado = run_agent("Como me llamo?", destino, hilo, saver)

        assert "Ana" in resultado.content
    finally:
        delete_thread(hilo)
