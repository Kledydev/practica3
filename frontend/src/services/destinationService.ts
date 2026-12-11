/**
 * Cliente del catalogo geografico.
 */
import { apiClient } from './apiClient'
import type { City, Country, GeoResult } from '@/types/api'

/** Paises disponibles. */
export async function fetchCountries(): Promise<Country[]> {
  const { data } = await apiClient.get<Country[]>('/destinations/countries')
  return data
}

/** Regiones o provincias de un pais. */
export async function fetchRegions(countryCode: string): Promise<string[]> {
  const { data } = await apiClient.get<string[]>('/destinations/regions', {
    params: { country: countryCode },
  })
  return data
}

/** Ciudades de un pais, opcionalmente acotadas a una region. */
export async function fetchCities(
  countryCode: string,
  region?: string,
): Promise<City[]> {
  const { data } = await apiClient.get<City[]>('/destinations/cities', {
    params: { country: countryCode, region: region || undefined },
  })
  return data
}

/**
 * Busca un lugar por nombre contra Nominatim / Open-Meteo.
 *
 * Sirve para destinos que no estan en el catalogo local. Requiere sesion:
 * el backend protege la cuota de los servicios externos.
 */
export async function searchDestinations(query: string): Promise<GeoResult[]> {
  const { data } = await apiClient.get<GeoResult[]>('/destinations/search', {
    params: { q: query, limit: 5 },
  })
  return data
}
