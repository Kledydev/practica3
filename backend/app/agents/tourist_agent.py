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

from app.agents.context import (
    DestinationContext,
    build_destination_context,
    clear_active_destination,
    set_active_destination,
)
from app.agents.models import get_chat_model
from app.agents.prompts import build_system_prompt
from app.core.config import settings
from app.core.exceptions import ModelError
from app.core.logging import get_logger
from app.rag.retriever import clear_last_retrieval, get_last_retrieval
from app.tools.documents import parse_rag_sources, parse_scope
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
    rag_sources: list[dict[str, Any]] = field(default_factory=list)
    scope: str | None = None
    scope_label: str | None = None

    @property
    def used_tools(self) -> bool:
        """True si el agente llamo al menos a una herramienta."""
        return bool(self.tool_calls)

    def to_sources(self) -> list[dict[str, Any]]:
        """Convierte el resultado en fuentes para el frontend.

        Las fuentes RAG se toman del ultimo resultado del retriever y se
        devuelven como `kind: "rag"` con documento, ubicacion, categoria y
        similitud. La llamada a `buscar_documentos` no se duplica como fuente
        de herramienta: su contenido ya esta representado por las fuentes RAG.
        """
        fuentes: list[dict[str, Any]] = list(self.rag_sources)

        # Si el ContextVar no sobrevivio (LangGraph puede cambiar de
        # contexto al ejecutar la herramienta), se reconstruyen las fuentes
        # desde el texto estructurado de `buscar_documentos`.
        if not fuentes:
            for llamada in self.tool_calls:
                if llamada.name == "buscar_documentos" and not llamada.is_error:
                    fuentes.extend(parse_rag_sources(llamada.output))

        for llamada in self.tool_calls:
            if llamada.is_error or llamada.name == "buscar_documentos":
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

    # Las herramientas leen el destino y dejan aqui las fuentes RAG que
    # devuelve el retriever. Se limpia antes de cada ejecucion para no
    # arrastrar resultados de la pregunta anterior.
    set_active_destination(destination)
    clear_last_retrieval()

    # Con memoria persistente el estado acumula todos los turnos. Se
    # registra cuantos mensajes habia antes para devolver solo el rastro de
    # herramientas de ESTE turno, no el de la conversacion completa.
    mensajes_previos = 0
    if config is not None:
        try:
            estado_previo = agent.get_state(config)
            valores = getattr(estado_previo, "values", None) or {}
            mensajes_previos = len(valores.get("messages", []))
        except Exception as exc:  # estado vacio o checkpointer recien creado
            logger.debug("No se pudo leer el estado previo del hilo: %s", exc)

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
    finally:
        clear_active_destination()

    retrieval = get_last_retrieval()
    messages: list[BaseMessage] = list(resultado.get("messages", []))
    nuevos = messages[mensajes_previos:] if mensajes_previos else messages
    trazas = _extract_tool_calls(nuevos)

    scope = retrieval.scope.level if retrieval is not None else None
    scope_label = retrieval.scope.label if retrieval is not None else None
    if scope is None:
        for llamada in trazas:
            if llamada.name == "buscar_documentos" and not llamada.is_error:
                alcance = parse_scope(llamada.output)
                if alcance is not None:
                    scope, scope_label = alcance
                    break

    return AgentResult(
        content=_extract_content(messages),
        tool_calls=trazas,
        messages=nuevos,
        rag_sources=retrieval.sources if retrieval is not None else [],
        scope=scope,
        scope_label=scope_label,
    )
