import { useQuery } from '@tanstack/react-query'

import {
  fetchCities,
  fetchCountries,
  fetchRegions,
  searchDestinations,
} from '@/services/destinationService'

/** Paises del catalogo. */
export function useCountries() {
  return useQuery({
    queryKey: ['destinations', 'countries'],
    queryFn: fetchCountries,
    staleTime: 10 * 60_000,
  })
}

/** Regiones de un pais. */
export function useRegions(countryCode: string | null) {
  return useQuery({
    queryKey: ['destinations', 'regions', countryCode],
    queryFn: () => fetchRegions(countryCode as string),
    enabled: Boolean(countryCode),
    staleTime: 10 * 60_000,
  })
}

/** Ciudades de un pais (y opcionalmente de una region). */
export function useCities(countryCode: string | null, region: string | null) {
  return useQuery({
    queryKey: ['destinations', 'cities', countryCode, region],
    queryFn: () => fetchCities(countryCode as string, region ?? undefined),
    enabled: Boolean(countryCode),
    staleTime: 10 * 60_000,
  })
}

/** Busqueda externa de un lugar que no esta en el catalogo. */
export function useDestinationSearch(query: string) {
  const limpia = query.trim()
  return useQuery({
    queryKey: ['destinations', 'search', limpia],
    queryFn: () => searchDestinations(limpia),
    enabled: limpia.length >= 3,
    staleTime: 5 * 60_000,
    retry: 0,
  })
}
