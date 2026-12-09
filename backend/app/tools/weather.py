"""Herramienta de clima: pronostico actual y de los proximos dias.

Datos de Open-Meteo (https://open-meteo.com), licence CC BY 4.0.
Sin clave de API. Limite gratuito: 600/min, 5.000/h, 10.000/dia, 300.000/mes,
solo para uso no comercial.

Los codigos WMO se traducen a texto para que el agente no tenga que
interpretarlos y no exponga numeros crudos al usuario.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from langchain_core.tools import tool

from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.tools.geo import geocode_one
from app.tools.http_client import ExternalClient

logger = get_logger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Nombres de los dias de la semana en espanol, indexados por el dia de la
# semana de Python (lunes = 0). Se calculan aqui porque la API devuelve
# solo fechas ISO y el agente tendria que adivinar el dia de la semana.
DIAS_SEMANA = (
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)

# Codigos WMO (Weather Merging) traducidos al espanol.
WMO_CODES: dict[int, str] = {
    0: "despejado",
    1: "mayormente despejado",
    2: "parcialmente nublado",
    3: "nublado",
    45: "niebla",
    48: "niebla con escarcha",
    51: "llovizna ligera",
    53: "llovizna moderada",
    55: "llovizna intensa",
    56: "llovizna helada ligera",
    57: "llovizna helada intensa",
    61: "lluvia ligera",
    63: "lluvia moderada",
    65: "lluvia intensa",
    66: "lluvia helada ligera",
    67: "lluvia helada intensa",
    71: "nieve ligera",
    73: "nieve moderada",
    75: "nieve intensa",
    77: "Granos de nieve",
    80: "chubascos ligeros",
    81: "chubascos moderados",
    82: "chubascos violentos",
    85: "chubascos de nieve ligeros",
    86: "chubascos de nieve intensos",
    95: "tormenta electrica",
    96: "tormenta electrica con granizo ligero",
    99: "tormenta electrica con granizo intenso",
}


@dataclass(frozen=True)
class WeatherReport:
    """Pronostico de un lugar."""

    place: str
    latitude: float
    longitude: float
    temperature: float
    humidity: float
    wind_speed: float
    current_code: int
    daily_max: list[float]
    daily_min: list[float]
    daily_codes: list[int]
    days: list[str]

    def to_text(self) -> str:
        """Representacion en texto para el agente."""
        lineas = [
            f"Clima actual en {self.place}: "
            f"{_describe(self.current_code)}, {self.temperature:.1f} °C, "
            f"humedad {self.humidity:.0f} %, viento {self.wind_speed:.0f} km/h.",
        ]

        if self.daily_max:
            lineas.append("Pronostico:")
            for dia, maxi, mini, code in zip(
                self.days, self.daily_max, self.daily_min, self.daily_codes
            ):
                lineas.append(
                    f"  - {_nombre_dia(dia)} ({dia}): {_describe(code)}, "
                    f"min {mini:.1f} °C, max {maxi:.1f} °C"
                )

        lineas.append("Fuente: Open-Meteo (CC BY 4.0).")
        return "\n".join(lineas)


def _nombre_dia(fecha_iso: str) -> str:
    """Convierte una fecha ISO en el nombre del dia de la semana.

    La API de Open-Meteo devuelve las fechas en formato ISO (AAAA-MM-DD).
    Sin esta conversion, el agente tiene que deducir el dia de la semana y
    se equivoca con frecuencia.
    """
    try:
        return DIAS_SEMANA[date.fromisoformat(fecha_iso).weekday()]
    except (ValueError, IndexError):
        return fecha_iso


def _describe(code: int) -> str:
    """Traduce un codigo WMO a texto legible."""
    return WMO_CODES.get(code, f"condiciones desconocidas (codigo {code})")


def _fetch_weather(latitude: float, longitude: float) -> dict:
    """Llama a la API de pronostico de Open-Meteo."""
    params: dict[str, object] = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": "auto",
        "forecast_days": 3,
    }
    with ExternalClient() as client:
        return client.get_json(FORECAST_URL, params)


def get_weather_report(
    city: str,
    country_code: str | None = None,
) -> WeatherReport | None:
    """Obtiene el clima actual y el pronostico de 3 dias para una ciudad."""
    place = geocode_one(city, country_code)
    if place is None:
        return None

    payload = _fetch_weather(place.latitude, place.longitude)

    current = payload.get("current") or {}
    daily = payload.get("daily") or {}

    try:
        return WeatherReport(
            place=place.describe(),
            latitude=place.latitude,
            longitude=place.longitude,
            temperature=float(current["temperature_2m"]),
            humidity=float(current["relative_humidity_2m"]),
            wind_speed=float(current["wind_speed_10m"]),
            current_code=int(current["weather_code"]),
            daily_max=[float(v) for v in daily.get("temperature_2m_max", [])],
            daily_min=[float(v) for v in daily.get("temperature_2m_min", [])],
            daily_codes=[int(v) for v in daily.get("weather_code", [])],
            days=list(daily.get("time", [])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        logger.warning("Respuesta de clima incompleta para %s: %s", place.name, exc)
        return None


@tool
def consultar_clima(ciudad: str, codigo_pais: str | None = None) -> str:
    """Consulta el clima actual y el pronostico de 3 dias de una ciudad.

    Usala cuando el usuario pregunte por el clima, la temperatura, si llueve,
    el viento o que ropa llevar. Devuelve el estado actual y el pronostico
    diario.

    Args:
        ciudad: Nombre de la ciudad, por ejemplo "Portoviejo".
        codigo_pais: Codigo ISO de 2 letras del pais (opcional, por ejemplo
            "EC"). Ayuda a desambiguar ciudades con el mismo nombre.
    """
    try:
        report = get_weather_report(ciudad, codigo_pais)
    except ExternalServiceError as exc:
        logger.warning("La herramienta de clima fallo: %s", exc.message)
        return (
            f"No se pudo consultar el clima de '{ciudad}' en este momento "
            f"({exc.message}). No inventes datos meteorologicos: informa al "
            "usuario de que la fuente externa no esta disponible."
        )
    if report is None:
        return (
            f"No se pudo obtener el clima de '{ciudad}'. "
            "Puede que el nombre de la ciudad no se haya reconocido. "
            "No inventes datos meteorologicos: informa al usuario de que la consulta fallo."
        )
    return report.to_text()
