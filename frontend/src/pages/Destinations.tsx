import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Search } from 'lucide-react'

import {
  useCities,
  useCountries,
  useDestinationSearch,
  useRegions,
} from '@/hooks/useDestinations'
import { useDestinationStore } from '@/stores/destinationStore'
import type { GeoResult } from '@/types/api'

/**
 * Selector de destino: pais > region > ciudad.
 *
 * El catalogo puede no tener regiones para un pais; en ese caso se salta
 * ese nivel y se eligen directamente las ciudades.
 */
export default function Destinations() {
  const [countryCode, setCountryCode] = useState<string | null>(null)
  const [region, setRegion] = useState<string | null>(null)
  const [city, setCity] = useState<string | null>(null)
  const [consulta, setConsulta] = useState('')
  const [busqueda, setBusqueda] = useState('')

  const destination = useDestinationStore((estado) => estado.destination)
  const setDestination = useDestinationStore((estado) => estado.setDestination)

  const { data: paises, isLoading: cargandoPaises } = useCountries()
  const { data: regiones } = useRegions(countryCode)
  const { data: ciudades, isLoading: cargandoCiudades } = useCities(countryCode, region)
  const {
    data: resultados,
    isFetching: buscando,
    error: errorBusqueda,
  } = useDestinationSearch(busqueda)

  function elegirPais(codigo: string, nombre: string) {
    setCountryCode(codigo)
    setRegion(null)
    setCity(null)
    setDestination({ country_code: codigo, country: nombre, region: null, city: null })
  }

  function elegirRegion(nombre: string) {
    setRegion(nombre)
    setCity(null)
    setDestination({ ...destination, region: nombre, city: null })
  }

  function elegirCiudad(nombre: string) {
    setCity(nombre)
    setDestination({ ...destination, city: nombre })
  }

  function elegirResultado(resultado: GeoResult) {
    setCountryCode(resultado.country_code || null)
    setRegion(resultado.region)
    setCity(resultado.name)
    setDestination({
      country_code: resultado.country_code || null,
      country: resultado.country || null,
      region: resultado.region,
      city: resultado.name,
    })
  }

  const hayRegiones = (regiones?.length ?? 0) > 0

  return (
    <div className="bg-hero-gradient min-h-screen px-4 py-10">
      <div className="mx-auto w-full max-w-3xl space-y-8">
        <header className="text-center">
          <h1 className="text-globe-900 text-3xl font-bold">Elige tu destino</h1>
          <p className="text-globe-700 mt-2">
            El guia turistico usara esta ubicacion para orientar sus respuestas.
          </p>
        </header>

        {/* --- Busqueda externa: cualquier lugar del mundo --- */}
        <section className="bg-white rounded-2xl px-6 py-6 shadow-sm">
          <h2 className="text-globe-800 mb-1 text-sm font-semibold tracking-wide uppercase">
            Buscar cualquier lugar
          </h2>
          <p className="text-globe-600 mb-4 text-sm">
            Si tu destino no esta en el catalogo, buscalo por nombre. Se resuelve
            con OpenStreetMap y Open-Meteo.
          </p>

          <form
            onSubmit={(evento) => {
              evento.preventDefault()
              setBusqueda(consulta)
            }}
            className="flex gap-2"
          >
            <input
              value={consulta}
              onChange={(evento) => setConsulta(evento.target.value)}
              placeholder="Ej.: Portoviejo, Ecuador"
              className="focus:ring-globe-500 border-globe-200 flex-1 rounded-xl border px-4 py-2.5 focus:ring-2 focus:outline-none"
            />
            <button
              type="submit"
              disabled={consulta.trim().length < 3 || buscando}
              className="bg-globe-600 hover:bg-globe-700 disabled:opacity-50 flex items-center gap-2 rounded-xl px-4 py-2.5 font-medium text-white transition-colors"
            >
              <Search className="size-4" />
              Buscar
            </button>
          </form>

          {buscando && <p className="text-globe-500 mt-3 text-sm">Buscando...</p>}

          {errorBusqueda && (
            <p className="mt-3 text-sm text-red-700">
              No se pudo consultar el geocodificador. Intenta de nuevo.
            </p>
          )}

          {resultados && resultados.length > 0 && (
            <ul className="mt-4 space-y-2">
              {resultados.map((resultado) => (
                <li key={`${resultado.label}-${resultado.lat}`}>
                  <button
                    onClick={() => elegirResultado(resultado)}
                    className="hover:bg-globe-50 border-globe-100 w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors"
                  >
                    <span className="text-globe-900 font-medium">
                      {resultado.label}
                    </span>
                    <span className="text-globe-500 ml-2 text-xs">
                      {resultado.source === 'nominatim'
                        ? 'OpenStreetMap'
                        : 'Open-Meteo'}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {resultados && resultados.length === 0 && busqueda && !buscando && (
            <p className="text-globe-500 mt-3 text-sm">
              No se encontro ningun lugar con ese nombre.
            </p>
          )}
        </section>

        {/* --- Paso 1: pais --- */}
        <section className="bg-white rounded-2xl px-6 py-6 shadow-sm">
          <h2 className="text-globe-800 mb-4 text-sm font-semibold tracking-wide uppercase">
            1. Pais
          </h2>

          {cargandoPaises ? (
            <p className="text-globe-600">Cargando paises...</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {paises?.map((pais) => (
                <button
                  key={pais.code}
                  onClick={() => elegirPais(pais.code, pais.name)}
                  className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                    countryCode === pais.code
                      ? 'bg-globe-600 text-white'
                      : 'bg-globe-50 text-globe-800 hover:bg-globe-100'
                  }`}
                >
                  {pais.name}
                </button>
              ))}
            </div>
          )}
        </section>

        {/* --- Paso 2: region (si existe) --- */}
        {countryCode && hayRegiones && (
          <section className="bg-white rounded-2xl px-6 py-6 shadow-sm">
            <h2 className="text-globe-800 mb-4 text-sm font-semibold tracking-wide uppercase">
              2. Region o provincia
            </h2>
            <div className="flex flex-wrap gap-2">
              {regiones?.map((nombre) => (
                <button
                  key={nombre}
                  onClick={() => elegirRegion(nombre)}
                  className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                    region === nombre
                      ? 'bg-globe-600 text-white'
                      : 'bg-globe-50 text-globe-800 hover:bg-globe-100'
                  }`}
                >
                  {nombre}
                </button>
              ))}
            </div>
          </section>
        )}

        {/* --- Paso 3: ciudad --- */}
        {countryCode && (
          <section className="bg-white rounded-2xl px-6 py-6 shadow-sm">
            <h2 className="text-globe-800 mb-4 text-sm font-semibold tracking-wide uppercase">
              {hayRegiones ? '3' : '2'}. Ciudad
            </h2>

            {cargandoCiudades ? (
              <p className="text-globe-600">Cargando ciudades...</p>
            ) : ciudades && ciudades.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {ciudades.map((ciudad) => (
                  <button
                    key={ciudad.name}
                    onClick={() => elegirCiudad(ciudad.name)}
                    className={`rounded-full px-4 py-2 text-sm font-medium transition-colors ${
                      city === ciudad.name
                        ? 'bg-globe-600 text-white'
                        : 'bg-globe-50 text-globe-800 hover:bg-globe-100'
                    }`}
                  >
                    {ciudad.name}
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-globe-600">
                No hay ciudades cargadas para este pais todavia.
              </p>
            )}
          </section>
        )}

        {/* --- Resumen --- */}
        {destination.country && (
          <section className="bg-globe-900 rounded-2xl px-6 py-6 text-white shadow-sm">
            <p className="text-globe-200 text-xs font-semibold tracking-wide uppercase">
              Tu destino
            </p>
            <p className="mt-2 text-xl font-semibold">
              {[destination.city, destination.region, destination.country]
                .filter(Boolean)
                .join(' > ')}
            </p>

            <div className="mt-5 flex flex-wrap gap-3">
              <Link
                to="/dashboard"
                className="rounded-full bg-white/15 px-5 py-2 text-sm font-medium transition-colors hover:bg-white/25"
              >
                Volver al panel
              </Link>
              <Link
                to="/chat"
                className="rounded-full bg-white px-5 py-2 text-sm font-medium text-globe-900 transition-colors hover:bg-globe-50"
              >
                Hablar con el guia
              </Link>
            </div>
          </section>
        )}
      </div>
    </div>
  )
}
