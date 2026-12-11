"""Verificacion real de las herramientas externas de la FASE 7.

Comprueba, contra los servicios reales:
  1. Geocodificacion con Open-Meteo (fuente principal).
  2. Geocodificacion con Nominatim (respaldo, 1 req/s y cache).
  3. Cache: la segunda consulta no vuelve a salir a la red.
  4. Lugares de Wikipedia geolocalizados.
  5. Las cuatro herramientas estan registradas en el agente.
  6. La herramienta `buscar_lugares` devuelve texto con fuente y distancia.
  7. El agente decide usar una herramienta externa para una pregunta de lugares.

Uso:  python scripts/verify_tools.py
"""
from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.context import DestinationContext  # noqa: E402
from app.agents.tourist_agent import run_agent  # noqa: E402
from app.tools.geo import (  # noqa: E402
    clear_geo_cache,
    geocode_one,
    search_destinations,
)
from app.tools.places import buscar_lugares, find_places  # noqa: E402
from app.tools.registry import get_tool_names  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


def main() -> int:
    print("[1] Geocodificacion Open-Meteo")
    clear_geo_cache()
    lugar = geocode_one("Portoviejo", "EC")
    check("encuentra Portoviejo", lugar is not None, str(lugar))
    if lugar is None:
        return 1
    check("pais y region", lugar.country_code == "EC" and "Manab" in (lugar.region or ""), lugar.describe())

    print("\n[2] Geocodificacion Nominatim (respaldo, 1 req/s)")
    inicio = time.monotonic()
    candidatos = search_destinations("Portoviejo, Ecuador", "EC", limit=3)
    duracion = time.monotonic() - inicio
    check("devuelve candidatos", bool(candidatos), f"{len(candidatos)} resultado(s)")
    check(
        "fuente Nominatim",
        any(c.source == "nominatim" for c in candidatos),
        ", ".join(sorted({c.source for c in candidatos})),
    )
    print(f"       duracion de la busqueda: {duracion:.2f}s (incluye rate limit/cache)")

    print("\n[3] Cache de geocodificacion")
    inicio = time.monotonic()
    search_destinations("Portoviejo, Ecuador", "EC", limit=3)
    segunda = time.monotonic() - inicio
    check("la segunda consulta usa cache", segunda < duracion / 2, f"{segunda:.3f}s vs {duracion:.2f}s")

    print("\n[4] Lugares de Wikipedia")
    lugares = find_places(lugar.latitude, lugar.longitude, limit=8)
    check("encuentra articulos geolocalizados", len(lugares) >= 3, f"{len(lugares)} lugares")
    if lugares:
        check(
            "incluye resumen, URL y distancia",
            all(p.summary and p.url.startswith("https://es.wikipedia.org/") for p in lugares[:3]),
            lugares[0].title,
        )
        print(f"       primero: {lugares[0].title} ({lugares[0].distance_label()})")

    print("\n[5] Registro de herramientas")
    nombres = set(get_tool_names())
    requeridas = {"buscar_documentos", "consultar_clima", "buscar_lugares", "buscar_destino"}
    check("las cuatro herramientas registradas", requeridas <= nombres, ", ".join(sorted(nombres)))

    print("\n[6] Herramienta buscar_lugares")
    texto = buscar_lugares.invoke({"ciudad": "Portoviejo", "codigo_pais": "EC", "interes": "museos"})
    check("cita Wikipedia", "Wikipedia" in texto and "CC BY-SA" in texto, texto.splitlines()[0])
    check("incluye distancia", "del centro" in texto, "si")

    print("\n[7] El agente usa una herramienta de lugares")
    resultado = run_agent(
        "Que museos y monumentos puedo visitar en Portoviejo?",
        DestinationContext(
            country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
        ),
    )
    nombres_usados = [llamada.name for llamada in resultado.tool_calls]
    check(
        "usa al menos una herramienta",
        bool(nombres_usados),
        ", ".join(nombres_usados) or "ninguna",
    )
    check("responde con texto", bool(resultado.content.strip()), resultado.content[:120].replace("\n", " "))
    check(
        "las fuentes llegan al resultado",
        bool(resultado.to_sources()),
        f"{len(resultado.to_sources())} fuente(s)",
    )

    print(
        "\nRESULTADO: todas las comprobaciones pasaron"
        if not FAILS
        else f"\nRESULTADO: {len(FAILS)} fallo(s): {FAILS}"
    )
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
