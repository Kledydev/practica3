"""Puntos de interes reales a partir de Wikipedia y OpenStreetMap.

La herramienta combina dos servicios gratuitos y sin clave:

- **Nominatim / Open-Meteo Geocoding** para convertir la ciudad en coordenadas.
- **Wikipedia en espanol** (`generator=geosearch`) para listar los articulos
  geolocalizados alrededor de esas coordenadas: monumentos, museos, plazas,
  iglesias, playas y otros lugares con articulo enciclopedico.

Cada resultado incluye un resumen del articulo y su URL, de modo que el
agente pueda citar la fuente y el usuario pueda ampliar la informacion.
Atribucion exigida: texto de Wikipedia bajo **CC BY-SA 4.0**.
"""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass

from langchain_core.tools import tool

from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.tools.geo import geocode_one
from app.tools.http_client import ExternalClient

logger = get_logger(__name__)

WIKIPEDIA_URL = "https://es.wikipedia.org/w/api.php"
MAX_RADIUS_METERS = 10_000
MIN_RADIUS_METERS = 500

# `generator=geosearch` devuelve cualquier articulo geolocalizado, no solo
# lugares turisticos: un suceso o una batalla tambien tienen coordenadas. El
# agente no debe recibir ese ruido como "lugar de interes". Se descartan por
# el comienzo del titulo, no por el resumen, para no tirar articulos validos
# como "Museo de la Guerra".
_TITULOS_NO_TURISTICOS = (
    "asesinato",
    "homicidio",
    "femicidio",
    "crimen",
    "masacre",
    "atentado",
    "accidente",
    "secuestro",
    "desaparicion",
    "batalla",
    "guerra",
    "terremoto",
    "inundacion",
    "pandemia",
    "epidemia",
    "elecciones",
    "caso ",
    "anexo:",
)


def _es_lugar_turistico(title: str) -> bool:
    """Descarta articulos de sucesos, batallas y anexos."""
    normalizado = _normalize(title).strip()
    return not normalizado.startswith(_TITULOS_NO_TURISTICOS)


@dataclass(frozen=True)
class PlaceSummary:
    """Articulo geolocalizado de Wikipedia."""

    title: str
    summary: str
    url: str
    latitude: float | None
    longitude: float | None
    distance_m: float | None

    def distance_label(self) -> str:
        """Distancia legible desde el centro de la ciudad."""
        if self.distance_m is None:
            return "distancia no disponible"
        if self.distance_m < 1000:
            return f"a {self.distance_m:.0f} m del centro"
        return f"a {self.distance_m / 1000:.1f} km del centro"


def _normalize(text: str) -> str:
    """Minusculas y sin tildes, para comparar intereses."""
    descompuesto = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros entre dos coordenadas."""
    radio_tierra = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radio_tierra * math.asin(math.sqrt(a))


def _clean_summary(extract: str, limit: int = 360) -> str:
    """Recorta el extracto sin cortar palabras a la mitad."""
    texto = " ".join((extract or "").split())
    if len(texto) <= limit:
        return texto
    recorte = texto[:limit]
    ultimo_espacio = recorte.rfind(" ")
    return (recorte[:ultimo_espacio] if ultimo_espacio > 0 else recorte).rstrip(".,;") + "..."


def _matches_interest(place: PlaceSummary, interest: str | None) -> bool:
    """Comprueba si un lugar encaja con el interes indicado.

    Se comparan palabras de mas de tres letras para evitar que "de" o "la"
    hagan coincidir cualquier articulo.
    """
    if not interest or not interest.strip():
        return True
    consulta = _normalize(interest)
    texto = _normalize(f"{place.title} {place.summary}")
    terminos = [t for t in consulta.replace(",", " ").split() if len(t) > 3]
    if not terminos:
        return consulta in texto

    def variantes(termino: str) -> set[str]:
        """Singular/plural basico: museos -> museo, playas -> playa."""
        formas = {termino}
        if termino.endswith("es") and len(termino) > 4:
            formas.add(termino[:-2])
        if termino.endswith("s") and len(termino) > 3:
            formas.add(termino[:-1])
        return formas

    return any(
        forma in texto for termino in terminos for forma in variantes(termino)
    )


def find_places(
    latitude: float,
    longitude: float,
    *,
    radius_m: int = MAX_RADIUS_METERS,
    limit: int = 10,
    interest: str | None = None,
) -> list[PlaceSummary]:
    """Busca articulos de Wikipedia geolocalizados alrededor de un punto."""
    radio = max(MIN_RADIUS_METERS, min(int(radius_m), MAX_RADIUS_METERS))
    limite = max(1, min(int(limit), 20))
    # Se piden mas candidatos de los necesarios: el filtro de titulos puede
    # descartar algunos y aun asi conviene devolver `limit` lugares utiles.
    candidatos = min(20, limite * 2)

    params: dict[str, object] = {
        "action": "query",
        "generator": "geosearch",
        "ggscoord": f"{latitude}|{longitude}",
        "ggsradius": radio,
        "ggslimit": candidatos,
        "prop": "extracts|coordinates|info",
        "inprop": "url",
        "exintro": 1,
        "explaintext": 1,
        "exchars": 600,
        "redirects": 1,
        "format": "json",
        "formatversion": 2,
    }

    with ExternalClient() as client:
        payload = client.get_json(WIKIPEDIA_URL, params)

    paginas = ((payload or {}).get("query") or {}).get("pages") or []
    if isinstance(paginas, dict):  # formatversion=1 por si la API cambia
        paginas = list(paginas.values())

    lugares: list[PlaceSummary] = []
    for pagina in paginas:
        if not isinstance(pagina, dict):
            continue
        titulo = str(pagina.get("title") or "").strip()
        if not titulo or not _es_lugar_turistico(titulo):
            continue

        coordenadas = pagina.get("coordinates") or []
        lat = lon = None
        distancia = None
        if coordenadas and isinstance(coordenadas[0], dict):
            try:
                lat = float(coordenadas[0]["lat"])
                lon = float(coordenadas[0]["lon"])
                distancia = _haversine_m(latitude, longitude, lat, lon)
            except (KeyError, TypeError, ValueError):
                lat = lon = distancia = None

        resumen = _clean_summary(str(pagina.get("extract") or ""))
        if not resumen:
            continue

        lugares.append(
            PlaceSummary(
                title=titulo,
                summary=resumen,
                url=str(pagina.get("fullurl") or ""),
                latitude=lat,
                longitude=lon,
                distance_m=distancia,
            )
        )

    lugares.sort(key=lambda p: (p.distance_m is None, p.distance_m or 0.0))
    filtrados = [lugar for lugar in lugares if _matches_interest(lugar, interest)]
    return filtrados[:limite]


@tool
def buscar_lugares(
    ciudad: str,
    interes: str | None = None,
    codigo_pais: str | None = None,
    radio_km: int = 10,
) -> str:
    """Busca monumentos, museos, plazas y lugares de interes de una ciudad.

    Usala cuando el usuario pregunte que visitar, que monumentos o museos hay,
    que lugares son imperdibles o que hay cerca de la ciudad. Devuelve
    articulos reales de Wikipedia geolocalizados, con un resumen, la distancia
    al centro de la ciudad y la URL de la fuente.

    Args:
        ciudad: Nombre de la ciudad, por ejemplo "Portoviejo".
        interes: Tipo de lugar o tema (opcional), por ejemplo "museos",
            "iglesias", "playas" o "monumentos".
        codigo_pais: Codigo ISO de 2 letras del pais (opcional, "EC").
        radio_km: Radio de busqueda en kilometros (1 a 10; por defecto 10).
    """
    lugar = geocode_one(ciudad, codigo_pais)
    if lugar is None:
        return (
            f"No se pudo localizar '{ciudad}'. Comprueba el nombre o indica el "
            "pais. No inventes lugares: pide al usuario que concrete el destino."
        )

    try:
        lugares = find_places(
            lugar.latitude,
            lugar.longitude,
            radius_m=radio_km * 1000,
            interest=interes,
        )
    except ExternalServiceError as exc:
        logger.warning("La herramienta de lugares fallo: %s", exc.message)
        return (
            f"No se pudo consultar la fuente de lugares en este momento "
            f"({exc.message}). No inventes monumentos ni museos: informa al "
            "usuario de que la fuente externa no esta disponible."
        )

    if not lugares:
        tematica = f" sobre '{interes}'" if interes else ""
        return (
            f"No se encontraron articulos de Wikipedia{tematica} en un radio "
            f"de {radio_km} km de {lugar.describe()}. No inventes lugares: "
            "indica que no hay datos disponibles con esa busqueda."
        )

    lineas = [
        f"Lugares de interes cerca de {lugar.describe()} "
        f"(radio {radio_km} km, ordenados por distancia):"
    ]
    for indice, sitio in enumerate(lugares, start=1):
        lineas.append(
            f"{indice}. {sitio.title} ({sitio.distance_label()})\n"
            f"   {sitio.summary}"
        )
        if sitio.url:
            lineas.append(f"   Fuente: {sitio.url}")

    lineas.append(
        "\nFuente: Wikipedia en espanol (CC BY-SA 4.0), articulos "
        "geolocalizados. Cita el titulo del articulo cuando uses un dato."
    )
    return "\n".join(lineas)
