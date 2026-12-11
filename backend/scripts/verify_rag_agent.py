"""Verificacion de que el agente usa la base de conocimientos y cita fuentes.

Comprueba:
  1. El agente llama a `buscar_documentos` por su cuenta.
  2. La respuesta usa informacion del documento recuperado (no inventa).
  3. La respuesta cita el nombre del documento.
  4. La respuesta declara el alcance de la informacion.
  5. Las fuentes RAG llegan al resultado del agente.
  6. Con un destino sin documentos, el agente lo reconoce.

Uso:  python scripts/verify_rag_agent.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.context import DestinationContext  # noqa: E402
from app.agents.tourist_agent import run_agent  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


PORToviejo = DestinationContext(
    country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
)


def main() -> int:
    print("[1] El agente consulta la base de conocimientos")
    resultado = run_agent(
        message="Que platos tipicos puedo probar en esta ciudad?",
        destination=PORToviejo,
    )
    check("el agente respondio", bool(resultado.content), resultado.content[:70])

    llamada_rag = [t for t in resultado.tool_calls if t.name == "buscar_documentos"]
    check("el agente llamo a buscar_documentos", bool(llamada_rag))
    if llamada_rag:
        salida = llamada_rag[0].output
        check("la herramienta devolvio fragmentos", "Fragmento 1" in salida)
        check("la herramienta declara el alcance", "Alcance:" in salida, salida.split("\n")[1] if "\n" in salida else "")
        check(
            "la herramienta nombra el documento",
            "Portoviejo, capital de Manabi" in salida,
            "documento Portoviejo, capital de Manabi",
        )

    print("\n[2] La respuesta usa el contenido recuperado")
    texto = resultado.content.lower()
    # El documento de Portoviejo habla de viche, encebollado, corviche y
    # tonga: si el agente los menciona, esta usando el documento.
    platos = [p for p in ("vich", "encebollado", "corviche", "tonga") if p in texto]
    check(
        "menciona platos del documento recuperado",
        len(platos) >= 2,
        ", ".join(platos),
    )

    print("\n[3] La respuesta cita la fuente")
    cita = any(
        frase in texto
        for frase in ("portoviejo, capital de manabi", "segun el documento", "documento")
    )
    check("cita el documento o su nombre", cita, resultado.content[:150])

    print("\n[4] Las fuentes RAG llegan al resultado")
    fuentes = resultado.to_sources()
    check("hay fuentes adjuntas", len(fuentes) >= 1, f"{len(fuentes)} fuente(s)")
    rag = [f for f in fuentes if f.get("kind") == "rag"]
    check("hay fuentes de tipo rag", len(rag) >= 1)
    if rag:
        primera = rag[0]
        check(
            "la fuente incluye el documento",
            bool(primera.get("title")),
            str(primera.get("title")),
        )
        check(
            "la fuente incluye la ubicacion",
            bool(primera.get("location")),
            str(primera.get("location")),
        )
        check(
            "la fuente incluye la similitud",
            primera.get("similarity") is not None,
            str(primera.get("similarity")),
        )

    print("\n[5] Destino sin documentos: el agente lo reconoce")
    sin_docs = run_agent(
        message="Cual es el telefono del museo de la ciudad?",
        destination=DestinationContext(
            country_code="JP", country="Japon", region="Tokio", city="Kioto"
        ),
    )
    check("el agente respondio", bool(sin_docs.content))
    lowered = sin_docs.content.lower()
    senales = [
        "no dispongo",
        "no tengo",
        "no encuentro",
        "no hay documentos",
        "no cuenta con",
        "base de conocimientos",
    ]
    check(
        "reconoce que no hay documentos para ese destino",
        any(p in lowered for p in senales),
        sin_docs.content[:160],
    )

    print("\n" + "=" * 60)
    if FAILS:
        print(f"RESULTADO: {len(FAILS)} fallo(s):")
        for f in FAILS:
            print(f"  - {f}")
        return 1
    print("RESULTADO: el agente usa la base de conocimientos y cita sus fuentes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
