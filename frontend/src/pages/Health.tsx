import { Link, useNavigate } from 'react-router-dom'

import { useHealth } from '@/hooks/useHealth'

/**
 * Pagina de comprobacion de conexion.
 *
 * Muestra el estado real de cada dependencia del backend (base de datos,
 * pgvector, proveedor de IA). Es la pantalla que se usara para validar la
 * integracion frontend-backend durante el desarrollo.
 */
export default function Health() {
  const { data, isLoading, error } = useHealth()
  const navigate = useNavigate()

  if (isLoading) {
    return (
      <div className="bg-hero-gradient flex min-h-screen items-center justify-center">
        <p className="text-globe-700">Consultando el estado del backend...</p>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="bg-hero-gradient flex min-h-screen flex-col items-center justify-center gap-4">
        <h1 className="text-globe-900 text-3xl font-bold">Sin conexion con el backend</h1>
        <p className="text-globe-700 max-w-md text-center">
          No se pudo contactar con la API. Comprueba que el backend este corriendo
          en <code className="text-globe-900">http://localhost:8000</code> y que
          <code className="text-globe-900">VITE_API_URL</code> apunte a el.
        </p>
        <button
          onClick={() => void navigate(0)}
          className="bg-globe-600 hover:bg-globe-700 rounded-full px-6 py-3 font-medium text-white"
        >
          Reintentar
        </button>
      </div>
    )
  }

  const comprobaciones: Array<{ etiqueta: string; valor: boolean; extra?: string }> = [
    { etiqueta: 'Base de datos (Neon Postgres)', valor: data.database },
    { etiqueta: 'Extension pgvector', valor: data.pgvector },
    { etiqueta: 'Vector store', valor: data.vector_store },
    { etiqueta: 'Proveedor de IA', valor: data.llm, extra: data.llm_detail },
  ]

  return (
    <div className="bg-hero-gradient flex min-h-screen flex-col items-center justify-center gap-8 px-6 py-12">
      <div className="text-center">
        <h1 className="text-globe-900 text-4xl font-bold">Estado del backend</h1>
        <p className="text-globe-700 mt-2">
          GlobeGuide AI v{data.version} · {data.app}
        </p>
      </div>

      <div className="w-full max-w-lg space-y-3">
        {comprobaciones.map((item) => (
          <div
            key={item.etiqueta}
            className="bg-white/70 flex items-center justify-between rounded-xl px-5 py-4 shadow-sm"
          >
            <div>
              <p className="text-globe-900 font-medium">{item.etiqueta}</p>
              {item.extra && <p className="text-globe-600 text-sm">{item.extra}</p>}
            </div>
            <span
              className={`rounded-full px-3 py-1 text-sm font-medium ${
                item.valor
                  ? 'bg-emerald-100 text-emerald-800'
                  : 'bg-red-100 text-red-800'
              }`}
            >
              {item.valor ? 'OK' : 'FALLO'}
            </span>
          </div>
        ))}
      </div>

      <div className="text-globe-600 text-sm">
        <p>LLM: {data.llm_model}</p>
        <p>Embeddings: {data.embedding_model}</p>
      </div>

      <Link to="/" className="text-globe-700 underline hover:text-globe-900">
        Volver al inicio
      </Link>
    </div>
  )
}
