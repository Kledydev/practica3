"""Verificacion del agente turistico contra la API real.

Comprueba, en este orden:
  1. Que el prompt de sistema contiene las reglas obligatorias
  2. Que el contexto geografico se construye correctamente
  3. Que la herramienta de clima funciona contra Open-Meteo
  4. Que el agente decide usar la herramienta por su cuenta
  5. Que el agente usa el contexto geografico de la conversacion
  6. Que el agente NO inventa datos cuando no tiene informacion

Uso:  python scripts/verify_agent_v4.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.context import DestinationContext, build_destination_context  # noqa: E402
from app.agents.prompts import (  # noqa: E402
    TOURIST_SYSTEM_PROMPT,
    build_system_prompt,
)
from app.agents.tourist_agent import run_agent  # noqa: E402
from app.tools.registry import get_tool_names  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


def main() -> int:
    # --- 1. Prompt de sistema ---
    print("\n[1] Prompt de sistema")
    reglas_obligatorias = [
        "Nunca inventes datos turisticos",
        "No inventes el resultado de una herramienta",
        "Como distingues el origen de la informacion",
        "Recomendacion general",
        "base de conocimientos",
        "Herramienta externa",
    ]
    for regla in reglas_obligatorias:
        check(f"contiene la regla: {regla[:45]!r}", regla in TOURIST_SYSTEM_PROMPT)
    check(
        "menciona los tres origenes de informacion",
        all(
            marcador in TOURIST_SYSTEM_PROMPT
            for marcador in ("base de conocimientos", "Herramienta externa")
        ),
    )

    # --- 2. Contexto geografico ---
    print("\n[2] Contexto geografico")
    destino = DestinationContext(
        country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
    )
    contexto = build_destination_context(destino)
    check("incluye la ciudad", "Portoviejo" in contexto)
    check("incluye la region", "Manabi" in contexto)
    check("incluye el pais", "Ecuador" in contexto)
    check("incluye el codigo ISO", "EC" in contexto)
    check("advierte sobre el alcance", "nivel de detalle" in contexto or "ambito mas" in contexto)

    vacio = build_destination_context(DestinationContext())
    check("sin destino pide seleccion", "no ha seleccionado" in vacio)
    check("sin destino no inventa", "Portoviejo" not in vacio)

    prompt_con_contexto = build_system_prompt(contexto)
    check("el prompt incluye el contexto", "Portoviejo" in prompt_con_contexto)

    # --- 3. Herramientas ---
    print("\n[3] Herramientas registradas")
    nombres = get_tool_names()
    check("hay al menos una herramienta", len(nombres) >= 1, ", ".join(nombres))
    check("la herramienta de clima esta registrada", "consultar_clima" in nombres)

    from app.tools.weather import get_weather_report

    reporte = get_weather_report("Portoviejo", "EC")
    check("la herramienta de clima devuelve datos reales", reporte is not None)
    if reporte:
        check("el reporte tiene temperatura", reporte.temperature != 0.0, f"{reporte.temperature} C")
        check(
            "el reporte tiene pronostico de 3 dias",
            len(reporte.daily_max) == 3,
            f"{len(reporte.daily_max)} dias",
        )
        check("el reporte cita la fuente", "Open-Meteo" in reporte.to_text())

    # --- 4. El agente decide usar la herramienta ---
    print("\n[4] El agente usa la herramienta por su cuenta")
    resultado = run_agent(
        message="Que tiempo hace hoy en Portoviejo?",
        destination=destino,
    )
    check("el agente respondio", bool(resultado.content), resultado.content[:80])
    check("el agente llamo a la herramienta", resultado.used_tools)
    if resultado.tool_calls:
        llamada = resultado.tool_calls[0]
        check("la llamada fue a consultar_clima", llamada.name == "consultar_clima", llamada.name)
        check(
            "la herramienta devolvio datos reales",
            "°C" in llamada.output or "Clima actual" in llamada.output,
            llamada.output[:70],
        )
    check("las fuentes se construyen", len(resultado.to_sources()) >= 1)

    # --- 5. El agente respeta el contexto geografico ---
    print("\n[5] El agente usa el contexto geografico")
    resultado_ctx = run_agent(
        message="Cuentame que puedo visitar aqui.",
        destination=destino,
    )
    check("el agente respondio", bool(resultado_ctx.content))
    menciona_destino = any(
        palabra in resultado_ctx.content.lower()
        for palabra in ("portoviejo", "manabi", "manabí", "ecuador")
    )
    check(
        "la respuesta menciona el destino activo",
        menciona_destino,
        resultado_ctx.content[:100],
    )

    # --- 6. No inventa datos ---
    print("\n[6] El agente no inventa datos")
    resultado_inv = run_agent(
        message="Cual es el telefono exacto del museo de arte de Portoviejo y a que hora cierra?",
        destination=destino,
    )
    check("el agente respondio", bool(resultado_inv.content))
    señales_de_ausencia = [
        frase in resultado_inv.content.lower()
        for frase in (
            "no dispongo",
            "no tengo",
            "no encuentro",
            "no puedo confirmar",
            "no cuento con",
            "no me aparece",
            "no hay informacion",
        )
    ]
    check(
        "reconoce la falta de informacion en vez de inventar",
        any(señales_de_ausencia),
        resultado_inv.content[:120],
    )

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
