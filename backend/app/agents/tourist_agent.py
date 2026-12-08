"""Agente turistico construido con `create_agent` de LangChain v1.

El agente combina:
- un prompt de sistema que define la personalid del guia y las reglas
  sobre el origen de la informacion,
- el contexto geografico activo (pais, region, ciudad),
- las herramientas externas registradas,
- un checkpointer opcional para la memoria persistente (FASE 8).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from langchain.agents import create_agent
from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.agents.context import DestinationContext, build_destination_context
from app.agents.models import get_chat_model
from app.agents.prompts import build_system_prompt
from app.core.config import settings
from app.core.exceptions import ModelError
from app.core.logging import get_logger
from app.tools.registry import get_tools

logger = get_logger(__name__)


@dataclass
class ToolCallTrace:
    """Rastro de una llamada a herramienta realizada por el agente."""

    name: str
    input: dict[str, Any]
    output: str
    is_error: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "input": self.input,
            "output": self.output,
            "is_error": self.is_error,
        }


@dataclass
class AgentResult:
    """Resultado de una ejecucion del agente."""

    content: str
    tool_calls: list[ToolCallTrace] = field(default_factory=list)
    messages: list[BaseMessage] = field(default_factory=list)

    @property
    def used_tools(self) -> bool:
        """True si el agente llamo al menos a una herramienta."""
        return bool(self.tool_calls)

    def to_sources(self) -> list[dict[str, Any]]:
        """Convierte las llamadas a herramienta en fuentes para el frontend.

        En la FASE 6 se añadirán las fuentes de tipo "rag" (documentos
        recuperados); aquí solo hay fuentes de tipo "tool".
        """
        fuentes: list[dict[str, Any]] = []
        for llamada in self.tool_calls:
            if llamada.is_error:
                continue
            fuentes.append(
                {
                    "kind": "tool",
                    "tool_name": llamada.name,
                    "title": llamada.name.replace("_", " ").capitalize(),
                    "detail": llamada.output[:600],
                    "url": None,
                }
            )
        return fuentes


def build_agent(
    destination: DestinationContext | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
) -> Any:
    """Construye el agente turistico.

    `checkpointer` se inyecta desde la FASE 8 para persistir la memoria
    por `thread_id`; mientras tanto puede ser `None`.
    """
    system_prompt = build_system_prompt(
        build_destination_context(destination) if destination else None
    )

    try:
        model = get_chat_model()
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(
            f"No se pudo inicializar el modelo de IA: {type(exc).__name__}: {exc}",
            "model_init_failed",
        ) from exc

    agent = create_agent(
        model=model,
        tools=get_tools(),
        system_prompt=system_prompt,
        checkpointer=checkpointer,
        name="globeguide_tourist_agent",
    )

    logger.info(
        "Agente construido: modelo=%s, herramientas=%s, destino=%s",
        settings.llm_model,
        [t.name for t in get_tools()],
        destination.location_label if destination else "sin definir",
    )
    return agent


def _extract_tool_calls(messages: list[BaseMessage]) -> list[ToolCallTrace]:
    """Extrae el rastro de llamadas a herramienta de los mensajes del agente."""
    traces: list[ToolCallTrace] = []

    # Los ToolMessage se emparejan con la llamada que los origino por id.
    llamadas_por_id: dict[str, dict[str, Any]] = {}
    for mensaje in messages:
        if getattr(mensaje, "type", None) == "tool":
            continue
        for llamada in getattr(mensaje, "tool_calls", None) or []:
            argumentos = llamada.get("args", {}) if isinstance(llamada, dict) else {}
            nombre = llamada.get("name", "") if isinstance(llamada, dict) else ""
            identificador = llamada.get("id", "") if isinstance(llamada, dict) else ""
            llamadas_por_id[identificador] = {"name": nombre, "input": argumentos}

    for mensaje in messages:
        if not isinstance(mensaje, ToolMessage):
            continue
        origen = llamadas_por_id.get(mensaje.tool_call_id, {})
        contenido = mensaje.content
        if not isinstance(contenido, str):
            contenido = str(contenido)
        traces.append(
            ToolCallTrace(
                name=origen.get("name", "herramienta_desconocida"),
                input=origen.get("input", {}),
                output=contenido,
                is_error=bool(getattr(mensaje, "status", None) == "error"),
            )
        )

    return traces


def _extract_content(messages: list[BaseMessage]) -> str:
    """Extrae el texto final de la respuesta del agente."""
    if not messages:
        return ""

    ultimo = messages[-1]
    contenido = getattr(ultimo, "content", "")

    # Gemini puede devolver una lista de bloques de contenido.
    if isinstance(contenido, str):
        return contenido

    if isinstance(contenido, list):
        textos = []
        for bloque in contenido:
            if isinstance(bloque, dict):
                texto = bloque.get("text") or bloque.get("content")
                if isinstance(texto, str):
                    textos.append(texto)
        return "\n".join(textos)

    return str(contenido)


def run_agent(
    message: str,
    destination: DestinationContext | None = None,
    thread_id: str | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
) -> AgentResult:
    """Ejecuta una peticion del usuario contra el agente.

    Sin `thread_id` ni `checkpointer` el agente no conserva memoria entre
    llamadas (FASE 8). Con ambos, cada `thread_id` mantiene su propio hilo
    de conversacion persistido.
    """
    agent = build_agent(destination=destination, checkpointer=checkpointer)

    config: dict[str, Any] | None = None
    if thread_id:
        # `checkpoint_ns` debe enviarse siempre: PostgresSaver.put() lo
        # extrae sin valor por defecto (a diferencia de get_tuple()).
        config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}

    try:
        resultado = agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
        )
    except Exception as exc:
        logger.error("Fallo la ejecucion del agente: %s: %s", type(exc).__name__, exc)
        raise ModelError(
            f"El agente no pudo completar la peticion: {type(exc).__name__}.",
            "agent_execution_failed",
        ) from exc

    messages: list[BaseMessage] = list(resultado.get("messages", []))
    return AgentResult(
        content=_extract_content(messages),
        tool_calls=_extract_tool_calls(messages),
        messages=messages,
    )
