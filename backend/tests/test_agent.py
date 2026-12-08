"""Pruebas del agente turistico.

Las pruebas que requieren la API de Gemini se marcan con `network` para
poder distinguirlas:  pytest -m "not network"  ejecuta solo las locales.
"""
from __future__ import annotations

import pytest

from app.agents.context import DestinationContext, build_destination_context
from app.agents.prompts import TOURIST_SYSTEM_PROMPT, build_system_prompt
from app.tools.registry import get_tool_names

pytestmark = pytest.mark.filterwarnings("ignore::UserWarning")


# --- Prompt de sistema ---------------------------------------------------

def test_prompt_prohibe_inventar_datos() -> None:
    """El prompt prohibe expresamente inventar datos turisticos."""
    assert "Nunca inventes datos turisticos" in TOURIST_SYSTEM_PROMPT
    assert "No inventes el resultado de una herramienta" in TOURIST_SYSTEM_PROMPT


def test_prompt_distingue_los_tres_origenes() -> None:
    """El prompt define los tres origenes de informacion."""
    assert "base de conocimientos" in TOURIST_SYSTEM_PROMPT
    assert "Herramienta externa" in TOURIST_SYSTEM_PROMPT
    assert "Recomendacion general" in TOURIST_SYSTEM_PROMPT


def test_prompt_admite_que_falte_informacion() -> None:
    """El prompt exige reconocer la falta de informacion y el alcance."""
    assert "falte informacion" in TOURIST_SYSTEM_PROMPT
    assert "Distingue el alcance de la informacion" in TOURIST_SYSTEM_PROMPT
    assert "en que nivel esta la informacion que usas" in TOURIST_SYSTEM_PROMPT


# --- Contexto geografico -------------------------------------------------

def test_contexto_incluye_todos_los_niveles() -> None:
    """El contexto refleja pais, region y ciudad."""
    destino = DestinationContext(
        country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
    )
    contexto = build_destination_context(destino)

    assert "Portoviejo" in contexto
    assert "Manabi" in contexto
    assert "Ecuador" in contexto
    assert "EC" in contexto


def test_contexto_sin_destino_pide_seleccion() -> None:
    """Sin destino, el agente pide que se elija uno."""
    contexto = build_destination_context(DestinationContext())
    assert "no ha seleccionado" in contexto
    assert "Pide que elija pais, region y ciudad" in contexto


def test_contexto_advierte_sobre_el_alcance() -> None:
    """El contexto advierte que los documentos pueden ser mas generales."""
    destino = DestinationContext(country="Ecuador", city="Portoviejo")
    contexto = build_destination_context(destino)
    assert "nivel de detalle" in contexto


def test_prompt_incorpora_el_contexto() -> None:
    """El prompt final incluye el contexto geografico."""
    destino = DestinationContext(country="Ecuador", city="Portoviejo")
    prompt = build_system_prompt(build_destination_context(destino))
    assert "Portoviejo" in prompt
    assert "Contexto geografico de esta conversacion" in prompt


# --- Herramientas ---------------------------------------------------------

def test_herramientas_registradas() -> None:
    """El agente tiene al menos una herramienta disponible."""
    nombres = get_tool_names()
    assert len(nombres) >= 1
    assert "consultar_clima" in nombres


# --- Pruebas que requieren red -------------------------------------------

@pytest.mark.network
def test_herramienta_clima_devuelve_datos_reales() -> None:
    """La herramienta de clima consulta Open-Meteo y devuelve datos."""
    from app.tools.weather import get_weather_report

    reporte = get_weather_report("Portoviejo", "EC")
    assert reporte is not None
    assert reporte.temperature != 0.0
    assert len(reporte.daily_max) == 3
    assert "Open-Meteo" in reporte.to_text()


@pytest.mark.network
def test_agente_decide_usar_la_herramienta() -> None:
    """El agente llama a la herramienta de clima sin que se le pida."""
    from app.agents.tourist_agent import run_agent

    resultado = run_agent(
        message="Que tiempo hace hoy en Portoviejo?",
        destination=DestinationContext(
            country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
        ),
    )

    assert resultado.content
    assert resultado.used_tools
    assert resultado.tool_calls[0].name == "consultar_clima"
    assert resultado.to_sources()


@pytest.mark.network
def test_agente_no_inventa_datos_ausentes() -> None:
    """Sin documentos, el agente reconoce que no tiene el dato."""
    from app.agents.tourist_agent import run_agent

    resultado = run_agent(
        message=(
            "Cual es el telefono exacto del museo de arte y a que hora cierra?"
        ),
        destination=DestinationContext(
            country_code="EC", country="Ecuador", region="Manabi", city="Portoviejo"
        ),
    )

    assert resultado.content
    lowered = resultado.content.lower()
    senales = (
        "no dispongo",
        "no tengo",
        "no encuentro",
        "no puedo confirmar",
        "no cuento con",
        "no hay informacion",
    )
    assert any(senal in lowered for senal in senales), resultado.content[:200]
