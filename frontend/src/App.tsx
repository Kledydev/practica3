import { Link } from 'react-router-dom'

/**
 * Punto de entrada temporal de la FASE 2.
 * La estructura de rutas definitiva se implementa en la FASE 9.
 */
export default function App() {
  return (
    <div className="bg-hero-gradient flex min-h-screen flex-col items-center justify-center gap-6 px-6 text-center">
      <h1 className="text-globe-900 text-5xl font-bold tracking-tight">
        GlobeGuide <span className="text-globe-500">AI</span>
      </h1>
      <p className="text-globe-700 max-w-xl text-lg">
        Asistente turistico inteligente con RAG, memoria persistente y herramientas
        externas.
      </p>

      <div className="bg-globe-900/5 flex flex-wrap items-center justify-center gap-3 rounded-full px-6 py-3 text-sm">
        <span className="text-globe-700">React 19</span>
        <span className="text-globe-400">·</span>
        <span className="text-globe-700">TypeScript 6</span>
        <span className="text-globe-400">·</span>
        <span className="text-globe-700">Vite 8</span>
        <span className="text-globe-400">·</span>
        <span className="text-globe-700">Tailwind 4</span>
      </div>

      <Link
        to="/health"
        className="bg-globe-600 hover:bg-globe-700 rounded-full px-6 py-3 font-medium text-white transition-colors"
      >
        Comprobar conexion con el backend
      </Link>
    </div>
  )
}
