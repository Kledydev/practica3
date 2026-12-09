import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuthStore } from '@/stores/authStore'

/**
 * Guarda de rutas privadas.
 *
 * Espera a que la sesion se revalide (`isLoading`) antes de decidir: si no,
 * al recargar la pagina se redirigiria al login aunque el token fuera valido.
 * Tras autenticarse, redirige a la pagina solicitada.
 */
export default function ProtectedRoute() {
  const isAuthenticated = useAuthStore((estado) => estado.isAuthenticated)
  const isLoading = useAuthStore((estado) => estado.isLoading)
  const location = useLocation()

  if (isLoading) {
    return (
      <div className="bg-hero-gradient flex min-h-screen items-center justify-center">
        <p className="text-globe-700">Comprobando tu sesion...</p>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }

  return <Outlet />
}
