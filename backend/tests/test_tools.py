"""Pruebas de las herramientas externas: geocodificacion y lugares.

Las pruebas unitarias sustituyen el cliente HTTP o los proveedores para no
depender de la red. Las marcadas con `network` consultan Open-Meteo,
Nominatim y Wikipedia de verdad.
"""
from __future__ import annotations

import pytest

from app.core.exceptions import ExternalServiceError
from app.tools.geo import (
    GeoPlace,
    clear_geo_cache,
    geocode,
    geocode_one,
    search_destinations,
)
from app.tools.places import (
    PlaceSummary,
    _matches_interest,
    _normalize,
    buscar_lugares,
    find_places,
)
from app.tools.registry import get_tool_names


# --- Registro -------------------------------------------------------------

def test_registro_incluye_las_cuatro_herramientas() -> None:
    nombres = set(get_tool_names())
    assert {
        "buscar_documentos",
        "consultar_clima",
        "buscar_lugares",
        "buscar_destino",
    } <= nombres


# --- Utilidades de lugares ------------------------------------------------

def test_normaliza_tildes_y_mayusculas() -> None:
    assert _normalize("Manabí") == "manabi"
    assert _normalize("MUSEOS") == "museos"


def test_el_interes_filtra_por_titulo_o_resumen() -> None:
    museo = PlaceSummary(
        title="Museo de la Cultura",
        summary="Espacio dedicado a la historia de la provincia.",
        url="https://es.wikipedia.org/wiki/Museo",
        latitude=-1.05,
        longitude=-80.45,
        distance_m=350.0,
    )
    playa = PlaceSummary(
        title="Playa de Crucita",
        summary="Balneario con oleaje tranquilo.",
        url="https://es.wikipedia.org/wiki/Crucita",
        latitude=-0.9,
        longitude=-80.5,
        distance_m=9000.0,
    )

    assert _matches_interest(museo, "museos")
    assert not _matches_interest(museo, "playas")
    assert _matches_interest(playa, "playa")
    assert _matches_interest(playa, None)


def test_etiqueta_de_distancia() -> None:
    cerca = PlaceSummary("A", "x", "", None, None, 850.0)
    lejos = PlaceSummary("B", "x", "", None, None, 2500.0)
    sin_datos = PlaceSummary("C", "x", "", None, None, None)

    assert cerca.distance_label() == "a 850 m del centro"
    assert lejos.distance_label() == "a 2.5 km del centro"
    assert sin_datos.distance_label() == "distancia no disponible"


# --- Geocodificacion: fallback y cache -----------------------------------

def _place(nombre: str, fuente: str) -> GeoPlace:
    return GeoPlace(
        name=nombre,
        country="Ecuador",
        country_code="EC",
        region="Manabi",
        latitude=-1.05,
        longitude=-80.45,
        source=fuente,
    )


def test_geocode_cae_a_nominatim_si_open_meteo_falla(monkeypatch) -> None:
    clear_geo_cache()

    def falla(*_args, **_kwargs):
        raise ExternalServiceError("caido", "external_unavailable")

    monkeypatch.setattr("app.tools.geo._geocode_open_meteo", falla)
    monkeypatch.setattr(
        "app.tools.geo._geocode_nominatim",
        lambda nombre, pais, count: [_place(nombre, "nominatim")],
    )

    lugares = geocode("Portoviejo", "EC")
    assert len(lugares) == 1
    assert lugares[0].source == "nominatim"


def test_geocode_devuelve_vacio_si_los_dos_proveedores_fallan(monkeypatch) -> None:
    clear_geo_cache()

    def falla(*_args, **_kwargs):
        raise ExternalServiceError("caido", "external_unavailable")

    monkeypatch.setattr("app.tools.geo._geocode_open_meteo", falla)
    monkeypatch.setattr("app.tools.geo._geocode_nominatim", falla)

    assert geocode("Ningun lugar", None) == []


def test_geocode_cachea_resultados(monkeypatch) -> None:
    clear_geo_cache()
    llamadas = {"total": 0}

    def proveedor(nombre: str, pais: str | None, count: int):
        llamadas["total"] += 1
        return [_place(nombre, "open-meteo")]

    monkeypatch.setattr("app.tools.geo._geocode_open_meteo", proveedor)

    assert geocode("Portoviejo", "EC")
    assert geocode("Portoviejo", "EC")
    assert llamadas["total"] == 1


def test_geocode_acepta_prefer_nominatim(monkeypatch) -> None:
    clear_geo_cache()
    orden: list[str] = []

    monkeypatch.setattr(
        "app.tools.geo._geocode_nominatim",
        lambda nombre, pais, count: orden.append("nominatim") or [],
    )
    monkeypatch.setattr(
        "app.tools.geo._geocode_open_meteo",
        lambda nombre, pais, count: orden.append("open-meteo")
        or [_place(nombre, "open-meteo")],
    )

    resultados = geocode("Portoviejo", "EC", prefer="nominatim")
    assert resultados[0].source == "open-meteo"
    assert orden == ["nominatim", "open-meteo"]


def test_place_to_dict_para_la_api() -> None:
    datos = _place("Portoviejo", "nominatim").to_dict()
    assert datos["label"] == "Portoviejo, Manabi, Ecuador"
    assert datos["lat"] == pytest.approx(-1.05)
    assert datos["source"] == "nominatim"


def test_geocode_descarta_un_pais_equivocado(monkeypatch) -> None:
    """Open-Meteo puede devolver una ciudad homonima de otro pais."""
    clear_geo_cache()

    def otro_pais(nombre: str, pais: str | None, count: int):
        return [
            GeoPlace(
                name=nombre,
                country="Colombia",
                country_code="CO",
                region="Caqueta",
                latitude=1.48,
                longitude=-75.28,
                source="open-meteo",
            )
        ]

    monkeypatch.setattr("app.tools.geo._geocode_open_meteo", otro_pais)
    monkeypatch.setattr(
        "app.tools.geo._geocode_nominatim",
        lambda nombre, pais, count: [_place(nombre, "nominatim")],
    )

    lugar = geocode_one("Montanita", "EC")
    assert lugar is not None
    assert lugar.country_code == "EC"
    assert lugar.source == "nominatim"


# --- Wikipedia: parseo de la respuesta -----------------------------------

def test_find_places_ordena_y_filtra(monkeypatch) -> None:
    payload = {
        "query": {
            "pages": [
                {
                    "title": "Asesinato de Sandra Villena",
                    "extract": "Suceso delictivo ocurrido en la ciudad.",
                    "fullurl": "https://es.wikipedia.org/wiki/Sandra_Villena",
                    "coordinates": [{"lat": -1.049, "lon": -80.449}],
                },
                {
                    "title": "Playa de Crucita",
                    "extract": "Balneario de la costa manabita.",
                    "fullurl": "https://es.wikipedia.org/wiki/Crucita",
                    "coordinates": [{"lat": -0.9, "lon": -80.5}],
                },
                {
                    "title": "Catedral de Portoviejo",
                    "extract": "Templo principal de la ciudad.",
                    "fullurl": "https://es.wikipedia.org/wiki/Catedral",
                    "coordinates": [{"lat": -1.05, "lon": -80.45}],
                },
            ]
        }
    }

    class ClienteFalso:
        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def get_json(self, *_args, **_kwargs):
            return payload

    monkeypatch.setattr("app.tools.places.ExternalClient", ClienteFalso)

    lugares = find_places(-1.05, -80.45, interest=None)
    assert [lugar.title for lugar in lugares] == [
        "Catedral de Portoviejo",
        "Playa de Crucita",
    ]

    filtrados = find_places(-1.05, -80.45, interest="catedral")
    assert [lugar.title for lugar in filtrados] == ["Catedral de Portoviejo"]


def test_find_places_descarta_sucesos_y_anexos(monkeypatch) -> None:
    payload = {
        "query": {
            "pages": [
                {
                    "title": "Asesinato de Sandra Villena",
                    "extract": "Suceso delictivo.",
                    "fullurl": "https://es.wikipedia.org/wiki/Sandra_Villena",
                    "coordinates": [{"lat": -1.05, "lon": -80.45}],
                },
                {
                    "title": "Anexo:Playas de Manabi",
                    "extract": "Listado de playas.",
                    "fullurl": "https://es.wikipedia.org/wiki/Anexo:Playas",
                    "coordinates": [{"lat": -1.05, "lon": -80.45}],
                },
                {
                    "title": "Museo de la Guerra",
                    "extract": "Museo historico de la ciudad.",
                    "fullurl": "https://es.wikipedia.org/wiki/Museo",
                    "coordinates": [{"lat": -1.05, "lon": -80.45}],
                },
            ]
        }
    }

    class ClienteFalso:
        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def get_json(self, *_args, **_kwargs):
            return payload

    monkeypatch.setattr("app.tools.places.ExternalClient", ClienteFalso)

    lugares = find_places(-1.05, -80.45, interest=None)
    # El museo se conserva: solo se descartan titulos que empiezan por un
    # termino de suceso, no cualquier resumen que mencione "guerra".
    assert [lugar.title for lugar in lugares] == ["Museo de la Guerra"]


# --- Pruebas con red -----------------------------------------------------

@pytest.mark.network
def test_geocodificacion_real_open_meteo() -> None:
    lugar = geocode_one("Portoviejo", "EC")
    assert lugar is not None
    assert lugar.country_code == "EC"
    assert "Manab" in (lugar.region or "")


@pytest.mark.network
def test_busqueda_real_en_nominatim() -> None:
    resultados = search_destinations("Portoviejo, Ecuador", "EC", limit=3)
    assert resultados
    assert resultados[0].source in {"nominatim", "open-meteo"}
    assert resultados[0].country_code == "EC"


@pytest.mark.network
def test_lugares_reales_desde_wikipedia() -> None:
    lugar = geocode_one("Portoviejo", "EC")
    assert lugar is not None

    lugares = find_places(lugar.latitude, lugar.longitude, limit=8)
    assert lugares
    assert all(sitio.title and sitio.summary for sitio in lugares)
    assert all(sitio.url.startswith("https://es.wikipedia.org/") for sitio in lugares)


@pytest.mark.network
def test_herramienta_buscar_lugares_cita_la_fuente() -> None:
    texto = buscar_lugares.invoke({"ciudad": "Portoviejo", "codigo_pais": "EC"})
    assert "Wikipedia" in texto
    assert "Portoviejo" in texto
