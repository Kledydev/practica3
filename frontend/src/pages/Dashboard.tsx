import { Link, useNavigate } from 'react-router-dom'

import { useAuthStore } from '@/stores/authStore'
import { useDestinationStore } from '@/stores/destinationStore'

/**
 * Panel principal del usuario autenticado.
 *
 * Muestra el destino activo, el acceso a las conversaciones y el cierre de
 * sesion. La gestion completa de conversaciones llega en la FASE 9.
 */
export default function Dashboard() {
  const navigate = useNavigate()
  const user = useAuthStore((estado) => estado.user)
  const logout = useAuthStore((estado) => estado.logout)
  const destination = useDestinationStore((estado) => estado.destination)

  async function cerrarSesion() {
    await logout()
    navigate('/login')
  }

  const destinoActivo =
    destination.city ?? destination.region ?? destination.country ?? 'Sin destino'

  return (
    <div className="bg-hero-gradient min-h-screen px-4 py-10">
      <div className="mx-auto w-full max-w-4xl space-y-8">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-globe-900 text-3xl font-bold">
              Hola, {user?.full_name ?? user?.username}
            </h1>
            <p className="text-globe-700 mt-1">Tu guia turistico te espera.</p>
          </div>

          <button
            onClick={() => void cerrarSesion()}
            className="bg-white text-globe-700 hover:bg-globe-50 rounded-full px-5 py-2 text-sm font-medium shadow-sm transition-colors"
          >
            Cerrar sesion
          </button>
        </header>

        <section className="grid gap-4 sm:grid-cols-3">
          <div className="bg-white rounded-2xl px-6 py-5 shadow-sm">
            <p className="text-globe-500 text-xs font-semibold tracking-wide uppercase">
              Destino actual
            </p>
            <p className="text-globe-900 mt-2 text-lg font-semibold">{destinoActivo}</p>
          </div>

          <div className="bg-white rounded-2xl px-6 py-5 shadow-sm">
            <p className="text-globe-500 text-xs font-semibold tracking-wide uppercase">
              Correo
            </p>
            <p className="text-globe-900 mt-2 text-lg font-semibold break-all">
              {user?.email}
            </p>
          </div>

          <div className="bg-white rounded-2xl px-6 py-5 shadow-sm">
            <p className="text-globe-500 text-xs font-semibold tracking-wide uppercase">
              Miembro desde
            </p>
            <p className="text-globe-900 mt-2 text-lg font-semibold">
              {user ? new Date(user.created_at).toLocaleDateString('es-ES') : '-'}
            </p>
          </div>
        </section>

        <section className="space-y-4">
          <h2 className="text-globe-800 text-lg font-semibold">Comienza a explorar</h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <Link
              to="/destinos"
              className="bg-white hover:bg-globe-50 rounded-2xl px-6 py-6 shadow-sm transition-colors"
            >
              <p className="text-globe-900 font-semibold">Elegir destino</p>
              <p className="text-globe-600 mt-1 text-sm">
                Selecciona pais, region y ciudad para orientar al agente.
              </p>
            </Link>

            <Link
              to="/chat"
              className="bg-white hover:bg-globe-50 rounded-2xl px-6 py-6 shadow-sm transition-colors"
            >
              <p className="text-globe-900 font-semibold">Abrir una conversacion</p>
              <p className="text-globe-600 mt-1 text-sm">
                Pregunta al guia turistico y conserva el hilo de la conversacion.
              </p>
            </Link>

            <Link
              to="/documentos"
              className="bg-white hover:bg-globe-50 rounded-2xl px-6 py-6 shadow-sm transition-colors"
            >
              <p className="text-globe-900 font-semibold">Base de conocimientos</p>
              <p className="text-globe-600 mt-1 text-sm">
                Sube documentos turisticos para que el agente cite datos verificados.
              </p>
            </Link>
          </div>
        </section>
      </div>
    </div>
  )
}
