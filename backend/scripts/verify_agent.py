"""Prueba de humo del agente LangChain contra la API real de Gemini.

Verifica:
  1. Que el modelo de chat se instancia y responde
  2. Que las embeddings se generan con la dimensionalidad configurada
  3. Que create_agent acepta el modelo y las herramientas
  4. Que el agente completa un turno con una herramienta externa

Uso:  python scripts/verify_agent.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent  # noqa: E402
from langchain_core.tools import tool  # noqa: E402

from app.core.config import settings  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


@tool
def ciudad_de_ejemplo(ciudad: str) -> str:
    """Herramienta de prueba. Devuelve un dato fijo sobre la ciudad."""
    return f"{ciudad} esta en Ecuador y es conocida por su gastronomia y su centro historico."


def main() -> int:
    print(f"Proveedor: {settings.llm_provider} | modelo: {settings.llm_model}")

    # --- 1. Modelo de chat ---
    print("\n[1] Modelo de chat")
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=settings.google_api_key,
            temperature=0.3,
        )
        response = llm.invoke("Responde solo con la palabra: OK")
        text = response.content if isinstance(response.content, str) else str(response.content)
        check("el modelo responde", "OK" in text.upper(), text[:60])
    except Exception as exc:
        check("el modelo responde", False, f"{type(exc).__name__}: {exc}")
        return 1

    # --- 2. Embeddings ---
    print("\n[2] Embeddings")
    try:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        embeddings = GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model,
            google_api_key=settings.google_api_key,
            output_dimensionality=settings.embedding_dimensions,
        )
        vector = embeddings.embed_query("Portoviejo, Manabi, Ecuador")
        norm = sum(v * v for v in vector) ** 0.5
        check(
            "dimensiones correctas",
            len(vector) == settings.embedding_dimensions,
            f"{len(vector)} dims, norma {norm:.4f}",
        )
        check("vector normalizado (norma ~1.0)", abs(norm - 1.0) < 0.05, f"{norm:.4f}")
    except Exception as exc:
        check("dimensiones correctas", False, f"{type(exc).__name__}: {exc}")

    # --- 3. create_agent ---
    print("\n[3] Agente con create_agent")
    try:
        agent = create_agent(
            model=llm,
            tools=[ciudad_de_ejemplo],
            system_prompt=(
                "Eres un guia turistico digital internacional. "
                "Responde de forma clara y organizada. "
                "Usa la herramienta ciudad_de_ejemplo cuando te pregunten por una ciudad."
            ),
        )
        check("el agente se construye", agent is not None, type(agent).__name__)
    except Exception as exc:
        check("el agente se construye", False, f"{type(exc).__name__}: {exc}")
        return 1

    # --- 4. Turno real con herramienta ---
    print("\n[4] Turno real del agente (usa la herramienta)")
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": " Cuentame sobre Portoviejo."}]}
        )
        messages = result["messages"]
        answer = messages[-1].content
        answer_text = answer if isinstance(answer, str) else str(answer)
        tool_used = any(m.type == "tool" for m in messages)
        check("el agente completo un turno", bool(answer_text), answer_text[:70])
        check("el agente uso la herramienta", tool_used)
        check(
            "la respuesta esta en espanol",
            any(w in answer_text.lower() for w in ("ecuador", "gastronom", "historic", "portoviejo")),
            "",
        )
    except Exception as exc:
        check("el agente completo un turno", False, f"{type(exc).__name__}: {exc}")

    print("\n" + "=" * 60)
    if FAILS:
        print(f"RESULTADO: {len(FAILS)} fallo(s):")
        for f in FAILS:
            print(f"  - {f}")
        return 1
    print("RESULTADO: agente verificado contra la API real")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
